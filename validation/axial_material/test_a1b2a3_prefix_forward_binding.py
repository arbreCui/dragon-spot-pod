"""Pure manufactured binding-chain tests: no file collector or child process."""
from __future__ import annotations
import copy
import base64
import hashlib
import json
from pathlib import Path
import types
import unittest
from unittest.mock import patch

import a1b2a3_prefix_forward_binding as b


def env_fixture():
    return dict(python_executable='/opt/spot/python3',python_version='manufactured-python',
        uid=501,euid=501,uname=['Darwin','current-host','27','kernel','arm64'],
        threads={key:'1' for key in b.THREADS})


def pin(name):
    return dict(path=str(b.CONTROL/name),size_bytes=1,sha256='a'*64)


def fixture(rebind=True):
    manifest=dict(sources=[dict(role='dragon_overlay',object=f'm{i:02}.o') for i in range(67)])
    overlay=[f'overlay-m{i:02}' for i in range(67)]
    labels=b.historical.expected_label_order(manifest,overlay)
    if not rebind:labels=[label for label in labels if not label.startswith('rebind-')]
    preparation=dict(control=b.MODE,limits=dict(b.LIMITS),paths=dict(b.PATHS),operation='build',resource_caps=b.CAPS,gc_qualification_pin=pin('GC_QUALIFICATION.json.gz'),copy_qualification_pin=pin('COPY_QUALIFICATION.json.gz'),
        source_pins={'source':pin('source')},tool_pins={'python':pin('python')},
        tool_aliases={'python':'/usr/bin/python3'})
    preparation['environment']=env_fixture()
    preparation['source_closure_sha256']=hashlib.sha256(b.old.canonical(preparation['source_pins'])).hexdigest()
    preparation['installed_libraries_pin']=pin('INSTALLED_LIBRARIES.json.gz')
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
    report['environment']=env_fixture()
    report['source_closure_sha256']=preparation['source_closure_sha256']
    report['owner_pid']=999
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


def chain_fixture(rebind=True):
    gate,prep,manifest,plans,_,overlay=fixture(rebind)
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
            (3 if rebind else 2) if serial<17 and serial%2==1 else 1 if serial<16 else 0)
        label=f'worker-{serial:02d}-{stage}';rp=pin(f'REQUEST_{serial:02d}.json.gz')
        bp=pin(f'BUNDLE_{serial:02d}.json.gz');sp=pin(f'STATE_{serial:02d}.json.gz')
        cp=registry.put(f'COMMANDS_{serial:02d}.json.gz',gate['commands'][:len(issued)])
        request=dict(schema=b.REQUEST_SCHEMA,stage=stage,owner_start=gate['owner_started'],paths=dict(b.PATHS),
            tools=dict(aliases=prep['tool_aliases'],pins=prep['tool_pins']),preparation_pin=pp,build_claim_pin=claim,
            gc_qualification_pin=prep['gc_qualification_pin'],copy_qualification_pin=prep['copy_qualification_pin'],state_pin=previous,completed_commands_pin=cp,bundle_path=bp['path'],state_path=sp['path'])
        registry.put(f'REQUEST_{serial:02d}.json.gz',request)
        job=dict(label=label,argv=[prep['tool_aliases']['python'],'-B','-s','-S',
            str(b.RUNTIME/'prefix_forward_worker.py'),'--request-pin',b.old.canonical(rp).decode()],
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
        state=dict(schema=b.STATE_SCHEMA,owner_start=gate['owner_started'],owner_pid=gate['owner_pid'],
            paths=dict(b.PATHS),source_manifest_sha256='b'*64,issued_jobs=copy.deepcopy(issued),
            stage_history=copy.deepcopy(history),order=order,env=env,next_stage=next_stage,
            preparation_pin=pp,build_claim_pin=claim,runtime_index=7,gc_qualification_pin=prep['gc_qualification_pin'],gc_policy=b.GC_POLICY,copy_qualification_pin=prep['copy_qualification_pin'],installed_libraries_pin=pin('INSTALLED_LIBRARIES.json.gz'),report=dict(commands=gate['commands'],gc_qualification_pin=prep['gc_qualification_pin'],gc_policy=b.GC_POLICY,copy_qualification_pin=prep['copy_qualification_pin'],installed_libraries_pin=pin('INSTALLED_LIBRARIES.json.gz')))
        registry.put(f'STATE_{serial:02d}.json.gz',state)
        bundle=dict(schema=b.BUNDLE_SCHEMA,status=b.WORKER_STATUS,stage=stage,
            owner_start=gate['owner_started'],source_manifest_sha256='b'*64,request_pin=rp,jobs=new_jobs,
            state_pin=sp,next_stage=next_stage,env=env,gc_qualification_pin=prep['gc_qualification_pin'],gc_policy=b.GC_POLICY,copy_qualification_pin=prep['copy_qualification_pin'],installed_libraries_pin=pin('INSTALLED_LIBRARIES.json.gz'))
        if serial==17:bundle['candidate_manifest_pin']=pin('candidate-manifest.json')
        registry.put(f'BUNDLE_{serial:02d}.json.gz',bundle)
        summary=dict(status=b.WORKER_STATUS,stage=stage,next_stage=next_stage,
            bundle_pin=bp,transport_executed=False,initialization_executed=False,gc_qualification_pin=prep['gc_qualification_pin'],gc_policy=b.GC_POLICY,copy_qualification_pin=prep['copy_qualification_pin'],installed_libraries_pin=pin('INSTALLED_LIBRARIES.json.gz'))
        lp=registry.put('worker-logs/'+label+'.log',summary)
        workers.append(dict(label=label,role='build-stage',stage=stage,request_pin=rp,report_pin=bp,
            log=lp,plan_pin=jp,plan_index=0,start_monotonic=clock,end_monotonic=clock+.1))
        gate['request_pins'].append(rp);gate['compiler_bundle_pins'].append(bp)
        previous=sp;clock+=.4+count*.2
    gate['workers']=[gate['workers'][0],*workers,gate['workers'][-1]]
    gate['candidate_manifest_pin']=pin('candidate-manifest.json');gate['final_worker_summary']=summary
    return registry,gate,prep,pp,jobs,order


class EnvironmentTests(unittest.TestCase):
    def test_complete_current_host(self):
        e=env_fixture();self.assertEqual(b.validate_environment(e,copy.deepcopy(e)),e)

    def test_hostname_is_strict_for_new_binding(self):
        a=env_fixture();a['uname'][1]='old-host'
        with self.assertRaises(b.Refusal):b.validate_environment(env_fixture(),a)

    def test_every_host_field_is_bound(self):
        for field,value in [('python_version','new'),('python_executable','/other/python'),
                            ('uid',502),('euid',502)]:
            actual=env_fixture();actual[field]=value
            with self.subTest(field=field),self.assertRaises(b.Refusal):
                b.validate_environment(env_fixture(),actual)
        for index in range(5):
            actual=env_fixture();actual['uname'][index]='different'
            with self.subTest(uname=index),self.assertRaises(b.Refusal):
                b.validate_environment(env_fixture(),actual)

    def test_missing_extra_and_invalid_types(self):
        variants=[]
        for key in env_fixture():
            value=env_fixture();del value[key];variants.append(value)
        variants += [dict(env_fixture(),extra=True),dict(env_fixture(),uid=True),
            dict(env_fixture(),uname='Darwin'),dict(env_fixture(),python_executable='relative')]
        for value in variants:
            with self.subTest(value=value),self.assertRaises(b.Refusal):b.validate_environment(value,value)

    def test_exact_five_single_thread_limits(self):
        for replacement in ({},dict.fromkeys(b.THREADS,'2'),dict.fromkeys(b.THREADS,1),
                            dict(env_fixture()['threads'],UNKNOWN='1')):
            value=env_fixture();value['threads']=replacement
            with self.subTest(threads=replacement),self.assertRaises(b.Refusal):
                b.validate_environment(value,value)


class PhaseTests(unittest.TestCase):
    def test_both_actual_rebind_boundaries(self):
        for rebind,total in ((False,110),(True,117)):
            jobs=fixture(rebind)[3];phases=b.phase_jobs(jobs)
            self.assertEqual(len(phases),18)
            self.assertEqual([len(phases[0]),len(phases[1])],[9,80])
            self.assertEqual(phases[-2:],[[],[]])
            self.assertEqual(sum(map(len,phases)),total)
            self.assertEqual([j for group in phases for j in group],jobs)

    def test_mixed_conditional_rebind(self):
        jobs=fixture()[3]
        jobs=[row for row in jobs if row['label'] not in ('rebind-Dragon','rebind-libgfortran.5.dylib')]
        phases=b.phase_jobs(jobs)
        self.assertEqual(sum(map(len,phases)),115)
        self.assertEqual(len(phases[3]),2)

    def test_dependency_runtime_order_cannot_change(self):
        jobs=fixture()[3];jobs[89],jobs[93]=jobs[93],jobs[89]
        with self.assertRaises(b.Refusal):b.phase_jobs(jobs)

    def test_sign_verify_cannot_be_swapped(self):
        jobs=fixture(False)[3];jobs[90],jobs[91]=jobs[91],jobs[90]
        with self.assertRaises(b.Refusal):b.phase_jobs(jobs)

    def test_commands_after_finalization_rejected(self):
        jobs=fixture(False)[3];jobs.append(dict(jobs[-1],label='extra'))
        with self.assertRaises(b.Refusal):b.phase_jobs(jobs)


class SupervisorTests(unittest.TestCase):
    def check_fixture(self,value):
        gate,prep,manifest,plans,workers,overlay=value
        return b.validate_supervisor(gate,prep,manifest,recipe_rows=plans,
            expected_workers=workers,overlay_order=overlay)

    def test_complete_actual_110_and_117(self):
        for rebind,count in ((False,110),(True,117)):
            result=self.check_fixture(fixture(rebind))
            self.assertEqual(result['commands'],count)
            self.assertTrue(result['serial_cleanup_verified'])

    def test_old_science_and_budget_cannot_migrate(self):
        for key,value in [('control','hold-prefix'),('resource_caps',dict(b.CAPS,source_bytes=100*2**20)),
                          ('paths',dict(b.PATHS,build='/private/tmp/old'))]:
            f=fixture();f[1][key]=value
            with self.subTest(field=key),self.assertRaises(b.Refusal):self.check_fixture(f)

    def test_source_digest_cannot_change(self):
        f=fixture();f[0]['source_closure_sha256']='b'*64
        with self.assertRaises(b.Refusal):self.check_fixture(f)

    def test_failed_or_unknown_raw_exit_rejected(self):
        for key,value in [('raw_status',None),('raw_status',256),('returncode',False),
                          ('exit_status_observed',False),('launch_attempts',2)]:
            f=fixture();f[0]['commands'][0][key]=value
            with self.subTest(field=key),self.assertRaises(b.Refusal):self.check_fixture(f)

    def test_group_absence_and_relinquished_ownership_required(self):
        f=fixture();f[0]['commands'][0]['cleanup']['group_observations']['native']['state']='UNKNOWN'
        with self.assertRaises(b.Refusal):self.check_fixture(f)
        f=fixture();f[0]['commands'][0]['cleanup']['native']['ownership_valid']=True
        with self.assertRaises(b.Refusal):self.check_fixture(f)

    def test_tree_rss_and_shared_300_seconds(self):
        for key,value in [('peak_process_tree_bytes',512*2**20),('elapsed_seconds',300),
                          ('conservative_hwm_sum_bytes',float('nan'))]:
            f=fixture();f[0][key]=value
            with self.subTest(field=key),self.assertRaises(b.Refusal):self.check_fixture(f)

    def test_child_overlap_not_hidden_by_timeline(self):
        f=fixture();f[0]['commands'][1]['start_monotonic']=f[0]['commands'][0]['start_monotonic']
        with self.assertRaises(b.Refusal):self.check_fixture(f)

    def test_different_host_before_binding_rejected(self):
        f=fixture();f[0]['environment']['uname'][1]='renamed-again'
        with self.assertRaises(b.Refusal):self.check_fixture(f)

    def test_runtime_execution_and_authority_rejected(self):
        f=fixture();f[0]['commands'][0]['argv'][0]='/path/Dragon'
        with self.assertRaises(b.Refusal):self.check_fixture(f)
        f=fixture();f[0]['execution_admitted']=True
        with self.assertRaises(b.Refusal):self.check_fixture(f)


class PersistentChainTests(unittest.TestCase):
    def read(self,f):
        registry,gate,prep,pp,jobs,order=f
        return b.compiler_evidence(registry,gate,prep,pp,jobs=jobs,order=order)

    def test_full_chain_both_command_counts(self):
        for rebind,count in ((False,110),(True,117)):
            rows,workers,evidence,state=self.read(chain_fixture(rebind))
            self.assertEqual((len(rows),len(workers),len(evidence)),(count,18,18))
            self.assertEqual(state['runtime_index'],7)

    def test_request_clock_and_old_schema_rejected(self):
        for key,value in [('owner_start',999),('schema','SPOT_PREFIX_BUILD_WORKER_REQUEST_V5'),
                          ('extra_pin',pin('unexpected'))]:
            f=chain_fixture();f[0].docs[str(b.CONTROL/'REQUEST_00.json.gz')][key]=value
            with self.subTest(field=key),self.assertRaises(b.Refusal):self.read(f)

    def test_previous_state_chain_cannot_be_skipped(self):
        f=chain_fixture();f[0].docs[str(b.CONTROL/'REQUEST_01.json.gz')]['state_pin']=None
        with self.assertRaises(b.Refusal):self.read(f)

    def test_actual_command_prefix_cannot_be_omitted(self):
        f=chain_fixture();f[0].docs[str(b.CONTROL/'COMMANDS_02.json.gz')].pop()
        with self.assertRaises(b.Refusal):self.read(f)

    def test_exact_phase_and_argv_required(self):
        f=chain_fixture();f[0].docs[str(b.CONTROL/'BUNDLE_03.json.gz')]['jobs'].pop()
        with self.assertRaises(b.Refusal):self.read(f)
        f=chain_fixture();f[0].docs[str(b.CONTROL/'BUNDLE_00.json.gz')]['jobs'][0]['argv'].append('--extra')
        with self.assertRaises(b.Refusal):self.read(f)

    def test_worker_owner_cannot_change(self):
        f=chain_fixture();f[0].docs[str(b.CONTROL/'STATE_01.json.gz')]['owner_pid']=1001
        with self.assertRaises(b.Refusal):self.read(f)

    def test_old_proof_pins_cannot_be_replaced(self):
        f=chain_fixture();f[0].docs[str(b.CONTROL/'BUNDLE_01.json.gz')]['gc_qualification_pin']=pin('new-GC')
        with self.assertRaises(b.Refusal):self.read(f)

    def test_worker_multithread_environment_rejected(self):
        f=chain_fixture();f[0].docs[str(b.CONTROL/'STATE_00.json.gz')]['env']['OMP_NUM_THREADS']='2'
        with self.assertRaises(b.Refusal):self.read(f)

    def test_final_candidate_pin_and_summary_exact(self):
        f=chain_fixture();f[1]['candidate_manifest_pin']=pin('other-candidate')
        with self.assertRaises(b.Refusal):self.read(f)
        f=chain_fixture();f[1]['final_worker_summary']['transport_executed']=True
        with self.assertRaises(b.Refusal):self.read(f)


def candidate_fixture():
    rows=[dict(path='src/manufactured-'+str(i)) for i in range(1478)]
    rows+=copy.deepcopy(rows[:9])
    manifest=dict(sources=rows);changed={'src/made.f90':b'made'};proof={'inverse_exact':True}
    preparation=dict(source_pins={'source':pin('source')})
    protocol={'mode':b.MODE};qualification={'compilation_executed':True,'execution_admitted':False}
    inventory={'Dragon':dict(pin('Dragon'),path=str(Path(b.PATHS['candidate'])/'Dragon'))}
    value=dict(schema=b.CANDIDATE_SCHEMA,status=b.CANDIDATE_STATUS,protocol=protocol,
        qualification=qualification,inventory=inventory,source_derivation=proof,
        provenance_pins=preparation['source_pins'],temporary_build_tree_required=False,
        build_report_temporary_paths_are_historical_only=True)
    return value,manifest,changed,proof,preparation,protocol,qualification


class CandidateTests(unittest.TestCase):
    def test_forward_scope_and_full_source_counts(self):
        value=candidate_fixture();self.assertEqual(b.candidate_shape(*value),value[0]['inventory'])

    def test_old_candidate_schema_and_qualifications_refused(self):
        for field,item in [('schema','SPOT_A1B2A3_PREFIX_CONTROL_CANDIDATE_V1'),
                           ('status','PASS_SOURCE_ONLY'),('protocol',{'mode':'hold-prefix'}),
                           ('qualification',{'execution_admitted':True})]:
            f=candidate_fixture();f[0][field]=item
            with self.subTest(field=field),self.assertRaises(b.Refusal):b.candidate_shape(*f)

    def test_source_omission_and_alias_collision_refused(self):
        f=candidate_fixture();f[1]['sources'].pop()
        with self.assertRaises(b.Refusal):b.candidate_shape(*f)
        f=candidate_fixture();f[2]['other/made.f90']=b'collision'
        with self.assertRaises(b.Refusal):b.candidate_shape(*f)

    def test_temporary_dependency_and_provenance_substitution_refused(self):
        for field,item in [('temporary_build_tree_required',True),
                          ('build_report_temporary_paths_are_historical_only',False),
                          ('provenance_pins',{}),('source_derivation',{'inverse_exact':False})]:
            f=candidate_fixture();f[0][field]=item
            with self.subTest(field=field),self.assertRaises(b.Refusal):b.candidate_shape(*f)
        f=candidate_fixture();f[0]['inventory']['Dragon']['path']='/private/tmp/Dragon'
        with self.assertRaises(b.Refusal):b.candidate_shape(*f)

    def test_missing_assembler_or_sdk_never_qualifies_toolchain(self):
        for missing in ('assembler_clang','sdk_settings','f951'):
            table={key:{} for key in ('fc','cc','make','cpp','ar','otool','install_name_tool','codesign','xcrun',
                'f951','cc1','collect2','ld','as','compiler_path','assembler_clang','sdk_path','sdk_settings')}
            del table[missing]
            with self.subTest(missing=missing),self.assertRaises(b.Refusal):
                b.complete_toolchain(MemoryRegistry(),{'toolchain':table},{},b.PATHS['candidate'])


class BindingBoundaryTests(unittest.TestCase):
    def test_temporary_and_old_candidate_paths_refused(self):
        registry=MemoryRegistry()
        with self.assertRaises(b.Refusal):b.persistent_doc(registry,pin('../outside.json'))
        for name in ('../escape','/absolute','logs/../escape','logs//x'):
            with self.subTest(name=name),self.assertRaises(b.Refusal):b.relative_name(name)

    def test_bindings_cannot_grant_transport_or_reuse_old_claim(self):
        value=dict(schema=b.SCHEMA,status=b.STATUS,mode=b.MODE,limits=b.LIMITS,resource_caps=b.CAPS,
            qualification=b.QUALIFICATION,transport_authorized=True,execution_admitted=False)
        with patch.object(b,'collect',side_effect=AssertionError('collector must not run')):
            with self.assertRaises(b.Refusal):b.verify_binding(value,lambda:None)
        self.assertFalse(b.QUALIFICATION['old_gc_proof_qualifies_new_forward_science'])
        self.assertEqual(b.QUALIFICATION['new_attempts_authorized'],0)

    def test_schema_relabel_rejected_before_readback(self):
        with patch.object(b,'collect',side_effect=AssertionError('collector must not run')):
            with self.assertRaises(b.Refusal):b.verify_binding({'schema':'SPOT_PREFIX_CONTROL_READONLY_BINDINGS_V5'},lambda:None)

    def test_independent_recheck_is_exact_and_remains_readonly(self):
        value=dict(schema=b.SCHEMA,status=b.STATUS,mode=b.MODE,limits=b.LIMITS,resource_caps=b.CAPS,
            qualification=b.QUALIFICATION,transport_authorized=False,execution_admitted=False,
            future_plan_or_transport_authorized=False,historical_qualifications_are_provenance_only=True,
            build_and_export_paths_are_archival_only=True,environment=env_fixture(),
            candidate={'candidate_manifest_pin':pin('candidate_manifest.json')},gate_report_pin=pin('BUILD_GATE.json.gz'),
            gate_tool_return_pin=pin('BUILD_GATE_TOOL_RETURN.json'),preparation_receipt_pin=pin('PREPARATION_BUILD.json.gz'),
            live_dependency_pins={'a':pin('a')},actual_build={'commands':110})
        with patch.object(b,'environment',return_value=env_fixture()),patch.object(b,'collect',return_value=copy.deepcopy(value)) as collect:
            result=b.verify_binding(value,lambda:None)
            self.assertEqual(collect.call_count,1)
            self.assertEqual(result['compiler_commands'],110)
            self.assertFalse(result['execution_admitted'])
            self.assertFalse(result['transport_authorized'])
        different=copy.deepcopy(value);different['live_dependency_pins']['a']['sha256']='f'*64
        with patch.object(b,'environment',return_value=env_fixture()),patch.object(b,'collect',return_value=different):
            with self.assertRaises(b.Refusal):b.verify_binding(value,lambda:None)


if __name__=='__main__':unittest.main()
