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
import gzip
import shutil
import tarfile
import tempfile
import time
import sys

import a1b2a3_active_build_binding as b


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
            str(b.RUNTIME/'prefix_forward_active_worker.py'),'--request-pin',b.old.canonical(rp).decode()],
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
        cursor=0 if serial<3 else min((serial-2)//2,7)
        state['runtime_index']=cursor
        state['runtime_phase']='verified' if 3<=serial<=15 and serial%2 else 'dependencies'
        names=('lib/libgfortran.5.dylib','lib/libquadmath.0.dylib','lib/libgcc_s.1.1.dylib',
               'Dragon','white_tracking','make_route_contract','white_fixture')
        state['report']['runtime_files']={name:pin(name) for name in names[:cursor]}
        state['report']['status']='PASS_SOURCE_BUILD_NO_TRANSPORT' if serial==17 else 'BUILDING'
        registry.put(f'STATE_{serial:02d}.json.gz',state)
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

    def test_last_two_stages_require_all_seven_signature_completions(self):
        for serial,key,value in ((16,'runtime_index',6),(16,'runtime_phase','verified')):
            f=chain_fixture();f[0].docs[str(b.CONTROL/f'STATE_{serial:02d}.json.gz')][key]=value
            with self.subTest(field=key),self.assertRaises(b.Refusal):self.read(f)
        f=chain_fixture();del f[0].docs[str(b.CONTROL/'STATE_16.json.gz')]['report']['runtime_files']['Dragon']
        with self.assertRaises(b.Refusal):self.read(f)
        f=chain_fixture();f[0].docs[str(b.CONTROL/'BUNDLE_16.json.gz')]['candidate_manifest_pin']=pin('early')
        with self.assertRaises(b.Refusal):self.read(f)
        f=chain_fixture();f[0].docs[str(b.CONTROL/'STATE_16.json.gz')]['report']['status']='PASS_SOURCE_BUILD_NO_TRANSPORT'
        with self.assertRaises(b.Refusal):self.read(f)


class FullSizeFinalization(unittest.TestCase):
    """Real 1487-row source plan and serialization; native rows/payloads mocked.

    No installed compiler or runtime is invoked. The two pre-final external
    checks (full exported tree and installed library identities) are explicit
    mocks; signature progress, complete dynamic recipe, actual file staging,
    complete candidate inventory and production-size metadata are exercised.
    """
    def test_full_117_stage_manifest_budget_and_readback(self):
        with patch.object(sys,'path',[str(b.RUNTIME),*sys.path]):
            import prefix_forward_active_worker as w
        old_control=b.ROOT/'validation/artifacts/a1b2a3-prefix-forward-build-20261031'
        prior_candidate=b.ROOT/'validation/artifacts/a1b2a3-prefix-runtime-20261029-installed-copy'
        def doc(path):
            data=path.read_bytes()
            return json.loads(gzip.decompress(data) if path.suffix=='.gz' else data)
        failed=doc(old_control/'BUILD_GATE.json.gz')
        retained=doc(old_control/'STATE_06.json.gz')
        preparation=doc(old_control/'PREPARATION_BUILD.json.gz')
        previous=doc(prior_candidate/'build_report.json')
        manifest,changed,proof=w.source.source_plan(b.MODE)
        self.assertEqual((len(manifest['sources']),len({r['path'] for r in manifest['sources']})),(1487,1478))
        plan=doc(b.FORWARD_CONTROL/'EXECUTION_PLAN.json.gz')
        declared=dict(plan['source_pins'])
        for folder,names in (
          (b.RUNTIME,('prefix_forward_active_build','test_prefix_forward_active_build',
            'prefix_forward_active_recipe','test_prefix_forward_active_recipe',
            'prefix_forward_active_supervisor','test_prefix_forward_active_supervisor',
            'prefix_forward_active_worker','test_prefix_forward_active_worker')),
          (b.FOLDER,('a1b2a3_prefix_forward_active_validation','test_a1b2a3_prefix_forward_active_validation',
            'a1b2a3_active_build_resources','a1b2a3_active_build_preparation',
            'test_a1b2a3_active_build_preparation','a1b2a3_active_build_binding',
            'test_a1b2a3_active_build_binding'))):
            for name in names:
                path=folder/(name+'.py');info=path.stat()
                declared[str(path)]=dict(w.pin(path),identity=b.old.identity(info))
        self.assertEqual(len(declared),212)
        rows=copy.deepcopy(failed['commands']+previous['commands'][98:])
        self.assertEqual(len(rows),117)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            paths={name:str(root/name) for name in ('export','build','candidate','control')}
            for name in ('export','build','control'):Path(paths[name]).mkdir()
            build=Path(paths['build']);(build/'logs').mkdir();(build/'runtime/lib').mkdir(parents=True)
            replace_paths={failed['paths'][key]:paths[key] for key in paths}
            replace_paths[previous['output']]=paths['build']
            replace_paths[str(b.historical.CONTROL/'packaging')]=paths['control']
            def rebase(value):
                if type(value) is dict:return {key:rebase(v) for key,v in value.items()}
                if type(value) is list:return [rebase(v) for v in value]
                if type(value) is str:
                    for old,new in sorted(replace_paths.items(),key=lambda pair:-len(pair[0])):
                        value=value.replace(old,new)
                return value
            rows=rebase(rows)
            with tarfile.open(old_control/'FAILED_NATIVE_EVIDENCE.tar.gz','r:gz') as archive:
                for index,row in enumerate(rows):
                    name=row['label']+'.log'
                    if index<98:data=archive.extractfile('logs/'+name).read()
                    else:data=(prior_candidate/'logs'/name).read_bytes()
                    if row['label'].startswith('dependencies-'):data=rebase(data.decode()).encode()
                    if row['label']=='base-libDragon.a':data+=b'\n'+b'MANUFACTURED_LOG_MARGIN_'*2849
                    target=build/'logs'/name;target.write_bytes(data);row['log']=w.pin(target)
            tools=preparation['tool_aliases']
            planned=w.recipe.plan(tools,paths['build'],tools['python'],mode=b.MODE)
            jobs=planned['metadata_jobs']+planned['compilation_jobs']
            for index,step in enumerate(planned['runtime_steps']):
                job=step['dependency_job'];jobs.append(job)
                jobs.extend(w.recipe.closure_jobs(tools,paths['build'],index,
                    (build/'logs'/(job['label']+'.log')).read_text()))
            self.assertEqual(len(jobs),117)
            owner_start=time.monotonic()-150
            for index,(row,job) in enumerate(zip(rows,jobs)):
                self.assertEqual(row['label'],job['label'])
                row.update({key:job[key] for key in ('argv','original_recipe_argv','cwd','timeout_seconds')})
                row.update(owner_started=owner_start,start_monotonic=owner_start+10+index*.1,
                    end_monotonic=owner_start+10+index*.1+.01,seconds=.01)
            runtime={}
            for name in w.RUNTIME_NAMES:
                path=build/'runtime'/name;path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes(('MANUFACTURED_NOT_EXECUTABLE:'+name).encode());runtime[name]=w.pin(path)
            report=rebase(retained['report'])
            report.update(runtime_files=runtime,toolchain={},schema='SPOT_A1B2A3_SOURCE_BUILD_RESULT_V1',
                mode=b.MODE,protocol=w.source.protocol(b.MODE))
            report['source_manifest'].update(path=str(Path(paths['export'])/'runtime/a1b2a3/source_manifest.json'),
                sha256=w.source.sha_bytes(w.recipe.canonical(manifest)),size_bytes=len(w.recipe.canonical(manifest)))
            receipt=dict(source_manifest_sha256=w.source.sha_bytes(w.recipe.canonical(manifest)),
                source_pins=declared,tool_aliases=tools,tool_pins={})
            state=dict(runtime_index=6,runtime_phase='verified',next_stage='next',issued_jobs=jobs,
                owner_start=owner_start,report=report,env={key:'1' for key in b.THREADS})
            # The real penultimate helper must admit the seventh completed
            # signature before the real finalizer can stage anything.
            state['report']['runtime_files'].pop(w.RUNTIME_ORDER[-1])
            writes=[]
            class FixtureGate:
                def checkpoint(self):pass
                def before_write(self,path,size,category):
                    self.checkpoint();path=Path(path)
                    if not path.is_relative_to(root):raise AssertionError('fixture escaped owned temporary root')
                    writes.append((str(path.relative_to(root)),size,category))
            gate=FixtureGate()
            source_check=unittest.mock.Mock()
            legacy=w.old.frozen.legacy();base=legacy.base()
            with patch.object(w,'PATHS',paths),patch.object(w.old.frozen,'legacy',return_value=legacy),\
                 patch.object(legacy,'base',return_value=base),patch.object(base,'check_sources',source_check),\
                 patch.object(w.historical,'recheck_library_inputs') as library_check:
                self.assertEqual(w.next_state(state,receipt,{rows[-1]['label']:rows[-1]}),[])
                self.assertEqual((state['runtime_index'],state['next_stage']),(7,'final'))
                observed=w.finalize_state(state,receipt,rows,gate,installed={})
                source_check.assert_called_once_with(Path(paths['export']),Path(paths['export'])/'runtime/a1b2a3/source_manifest.json')
                library_check.assert_called_once()
                self.assertIsNone(state['next_stage'])
                candidate=Path(paths['candidate'])
                saved=w.validate_candidate(candidate,manifest,changed,proof)
                self.assertEqual(saved['schema'],b.CANDIDATE_SCHEMA)
                self.assertEqual(saved['provenance_pins'],declared)
                self.assertEqual(w.pin(candidate/'candidate_manifest.json'),observed)
                self.assertEqual(len([name for name in saved['inventory'] if name.startswith('logs/')]),117)
                self.assertTrue(any(category=='candidate_source' for _,_,category in writes))
                self.assertEqual(len(doc(candidate/'derived_manifest.json')['sources']),1487)
                # Normalize only fixture path text for the exact production
                # path-length forecast. Preserve all real metadata/log bytes.
                def production(value):
                    if type(value) is dict:return {key:production(v) for key,v in value.items()}
                    if type(value) is list:return [production(v) for v in value]
                    if type(value) is str:
                        for key,fixture in paths.items():value=value.replace(fixture,b.PATHS[key])
                    return value
                size=0
                for path in candidate.rglob('*'):
                    if not path.is_file() or str(path.relative_to(candidate)) in w.RUNTIME_NAMES:continue
                    if path.suffix=='.json':size+=len(w.recipe.canonical(production(doc(path))))
                    else:size+=path.stat().st_size
                self.assertLess(size,2*2**20,'actual-sized final metadata plus 64KiB margin exceeds candidate source cap')
                self.assertGreater(size,1_900_000)
                # The final candidate reader must not require the temporary
                # build/export trees after all bytes have been copied.
                shutil.rmtree(build);shutil.rmtree(Path(paths['export']))
                self.assertEqual(w.validate_candidate(candidate,manifest,changed,proof)['inventory'],saved['inventory'])
                (candidate/'derived_sources'/Path(next(iter(changed))).name).write_bytes(b'altered')
                with self.assertRaises(RuntimeError):w.validate_candidate(candidate,manifest,changed,proof)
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
            resource_paths=b.RESOURCE_PATHS,accounted_root_count=200,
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


class ActiveHistoryTests(unittest.TestCase):
    def setUp(self):
        self.pins={k:dict(path=str(path),size_bytes=1,sha256=sha)
            for k,(path,sha) in b.FORWARD_EVIDENCE.items()}
        inputs={str(i):dict(path='/old/input/'+str(i),size_bytes=1,sha256='a'*64) for i in range(10)}
        staged={n:dict(p,path=str(b.FORWARD_OUTPUT/'context'/n)) for n,p in inputs.items()}
        self.plan=dict(mode='first-forward-prefix',output_path=str(b.FORWARD_OUTPUT),
            context_path=str(b.FORWARD_OUTPUT/'context'),claim_path=str(b.FORWARD_CONTROL/'EXECUTION_CLAIM.json'),
            input_pins=inputs,staged_input_pins=staged,source_pins={str(i):{} for i in range(197)})
        self.result=dict(status='STOPPED_DIAGNOSTIC_FAILURE_NO_RETRY',transport_started=None)
    def verify(self):
        return b.validate_forward_failure(self.plan,self.result,self.pins)
    def test_original_null_field_and_failure_remain_separate_from_observation(self):
        v=self.verify()
        self.assertIsNone(v['original_transport_started_field'])
        self.assertTrue(v['observed_transport_preserved_separately'])
        self.assertEqual(v['scientific_status'],'INDETERMINATE')
        self.assertFalse(v['old_claim_reusable'])
        self.assertEqual(v['new_attempts_authorized'],0)
    def test_each_frozen_evidence_required_and_bound(self):
        for key in b.FORWARD_EVIDENCE:
            for field,value in (('sha256','f'*64),('path','/wrong')):
                with self.subTest(key=key,field=field):
                    pins=copy.deepcopy(self.pins);pins[key][field]=value
                    with self.assertRaises(b.Refusal):b.validate_forward_failure(self.plan,self.result,pins)
        pins=copy.deepcopy(self.pins);del pins['context']
        with self.assertRaises(b.Refusal):b.validate_forward_failure(self.plan,self.result,pins)
    def test_old_failure_cannot_be_promoted_or_null_rewritten(self):
        for field,value in (('status','PASS'),('transport_started',False),('transport_started',True)):
            result=dict(self.result);result[field]=value
            with self.assertRaises(b.Refusal):b.validate_forward_failure(self.plan,result,self.pins)
        result=dict(self.result);del result['transport_started']
        with self.assertRaises(b.Refusal):b.validate_forward_failure(self.plan,result,self.pins)
    def test_full_ten_inputs_and197_sources(self):
        for field in ('input_pins','staged_input_pins','source_pins'):
            p=copy.deepcopy(self.plan);p[field].pop(next(iter(p[field])))
            with self.assertRaises(b.Refusal):b.validate_forward_failure(p,self.result,self.pins)
        p=copy.deepcopy(self.plan);p['staged_input_pins']['0']['sha256']='b'*64
        with self.assertRaises(b.Refusal):b.validate_forward_failure(p,self.result,self.pins)
    def test_context_output_cannot_replace_init_or_old_mode(self):
        for field,value in (('mode',b.MODE),('claim_path',str(b.CONTROL/'BUILD_LAUNCH.json.gz')),
                            ('context_path',str(b.FORWARD_OUTPUT))):
            p=copy.deepcopy(self.plan);p[field]=value
            with self.assertRaises(b.Refusal):b.validate_forward_failure(p,self.result,self.pins)
        p=copy.deepcopy(self.plan);p['staged_input_pins']['0']['path']=self.pins['context']['path']
        with self.assertRaises(b.Refusal):b.validate_forward_failure(p,self.result,self.pins)
    def test_new_identity_and_resource_scope(self):
        self.assertEqual(b.MODE,'first-forward-prefix-active-loop')
        self.assertEqual(set(b.RESOURCE_PATHS),{'export','build','candidate','control','backup'})
        self.assertEqual(set(b.PATHS),{'export','build','candidate','control'})
        self.assertEqual(b.CAPS,dict(fresh_bytes=53*2**27,source_bytes=336*2**20))
        self.assertEqual(b.QUALIFICATION['new_attempts_authorized'],0)
        self.assertFalse(b.QUALIFICATION['numerical_equivalence_claimed'])
    def test_full_backup_root_and_all_envelopes_are_required(self):
        value=dict(root_paths=['/old/'+str(i) for i in range(195)]+list(b.RESOURCE_PATHS.values()),
            resource_paths=b.RESOURCE_PATHS,resource_envelopes=b.proposal.PHYSICAL,
            source_resource_envelopes=b.proposal.SOURCE)
        b.validate_accounting_scope(value)
        for field in ('resource_paths','resource_envelopes','source_resource_envelopes'):
            bad=copy.deepcopy(value);del bad[field]['backup']
            with self.assertRaises(b.Refusal):b.validate_accounting_scope(bad)
        for roots in (value['root_paths'][:-1],value['root_paths'][:-1]+['/other'],
                      value['root_paths'][:-1]+[value['root_paths'][0]]):
            with self.assertRaises(b.Refusal):b.validate_accounting_scope(dict(value,root_paths=roots))


class PersistentPreparationTests(unittest.TestCase):
    def fixture(self):
        backup=Path(b.RESOURCE_PATHS['backup'])
        def p(path):return dict(path=str(path),size_bytes=1,sha256='a'*64)
        bp=p(b.CONTROL/'RETAINED_BASELINE.json.gz');ap=p(b.CONTROL/'RESOURCE_AUTHORIZATION.json.gz')
        rp=p(b.CONTROL/'RESOURCES_BUILD.json.gz')
        pending=dict(retention_pin=p(backup/'PENDING_RETENTION.json.gz'),
            archive_pin=p(backup/'PENDING_EVIDENCE_SUPPLEMENT.tar.xz'))
        implementation=dict(retention_pin=p(backup/'IMPLEMENTATION_RETENTION_02.json.gz'),
            archive_pin=p(backup/'IMPLEMENTATION_SUPPLEMENT_02.tar.xz'))
        prep=dict(resource_report_pin=rp,authorization_pin=ap,source_pins={'s':p('/source')},
                  implementation_backup=implementation)
        baseline=dict(authorization_pin=ap,source_pins=prep['source_pins'],pending_backup=pending)
        documents={rp['path']:dict(retained_resources=dict(baseline_pin=bp)),bp['path']:baseline,
                   ap['path']:{},pending['retention_pin']['path']:{},implementation['retention_pin']['path']:{}}
        actual={pin['path']:copy.deepcopy(pin) for pin in (bp,ap,rp,*pending.values(),*implementation.values())}
        class Registry:
            def __init__(self):self.seen={};self.docs=copy.deepcopy(documents)
            def add(self,path,expected=None):
                observed=copy.deepcopy(actual[str(path)])
                if expected is not None:b.same_pin(expected,observed)
                self.seen[str(path)]=observed
                return observed
            def doc(self,path,expected=None):
                observed=self.add(path,expected)
                return copy.deepcopy(self.docs[str(path)]),observed
        return Registry(),prep,bp
    def test_all_seven_persistent_dependencies_registered(self):
        registry,prep,bp=self.fixture()
        result=b.preparation_dependency_closure(registry,prep)
        self.assertEqual(len(registry.seen),7)
        self.assertEqual(result['baseline_pin'],bp)
        self.assertEqual(set(result['backups']),{'pending','implementation'})
        self.assertTrue(all(v['archive_pin']['path'] in registry.seen for v in result['backups'].values()))
    def test_foreign_baseline_backup_and_authorization_refused(self):
        for kind in ('baseline','archive','authorization','source'):
            registry,prep,bp=self.fixture()
            baseline=registry.docs[bp['path']]
            if kind=='baseline':registry.docs[prep['resource_report_pin']['path']]['retained_resources']['baseline_pin']['path']='/wrong/baseline'
            elif kind=='archive':prep['implementation_backup']['archive_pin']['path']='/wrong/archive.tar.xz'
            elif kind=='authorization':baseline['authorization_pin']['sha256']='b'*64
            else:baseline['source_pins']={}
            with self.subTest(kind=kind),self.assertRaises(b.Refusal):b.preparation_dependency_closure(registry,prep)
    def test_archive_and_retention_exact_bytes_required(self):
        for role in ('archive_pin','retention_pin'):
            registry,prep,_=self.fixture()
            prep['implementation_backup'][role]['sha256']='b'*64
            with self.assertRaises(b.Refusal):b.preparation_dependency_closure(registry,prep)
    def test_original_backup_names_cannot_replace_repaired_sources(self):
        for role,name in (('archive_pin','IMPLEMENTATION_SUPPLEMENT.tar.xz'),
                          ('retention_pin','IMPLEMENTATION_RETENTION.json.gz')):
            registry,prep,_=self.fixture()
            prep['implementation_backup'][role]['path']=str(Path(b.RESOURCE_PATHS['backup'])/name)
            with self.assertRaises(b.Refusal):b.preparation_dependency_closure(registry,prep)


if __name__=='__main__':unittest.main()

