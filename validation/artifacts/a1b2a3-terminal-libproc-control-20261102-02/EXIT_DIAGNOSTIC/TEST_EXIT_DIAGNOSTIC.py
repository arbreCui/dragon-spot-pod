"""Pure tests only: no real PID, process, libproc handle, directory or probe."""
from __future__ import annotations
import ast
import copy
import ctypes
import errno
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest import mock

sys.path.insert(0,str(Path(__file__).resolve().parent))
import EXIT_DIAGNOSTIC_RUNNER as m


def pin(path):
    return dict(path=str(path),sha256='a'*64,size_bytes=17,identity=[1,2,0o100644,1,17,100,100])


def preparation():
    pins={f'/synthetic/source-{i}.py':pin(f'/synthetic/source-{i}.py') for i in range(295)}
    observer=pin(m.s.OBSERVER_SOURCE);pins[observer['path']]=observer
    return dict(schema='SPOT_PREFIX_FORWARD_TERMINAL_LIBPROC_PREPARATION_V1',status='PASS_PREPARATION_ONLY',
        operation='build',paths=dict(m.s.PATHS),limits=dict(m.s.LIMITS),resource_caps=dict(m.CAPS),
        source_pins=pins,source_closure_sha256=m.s.hashlib.sha256(m.s.raw_json(pins)).hexdigest(),
        transport_authorized=False,initialization_authorized=False,execution_admitted=False,
        observer_policy=dict(m.s.OBSERVER_POLICY),observer_source_pin=observer,
        observer_qualification_pin=pin(m.s.OBSERVER_SOURCE.parent/'MONITOR_STUDY_V2_RESULT.json.gz'),
        observer_qualification_tool_pin=pin(m.s.OBSERVER_SOURCE.parent/'MONITOR_V2_STUDY_TOOL.json.gz'),
        tool_aliases={'python':'/synthetic/python','ps':'/synthetic/ps'},tool_pins={})


def plan_fixture():
    prep=preparation();sources=copy.deepcopy(prep['source_pins'])
    sources.update({str(m.D/name):pin(m.D/name) for name in m.SOURCE_NAMES})
    plan=m.plan_template(preparation=prep,preparation_pin=pin(m.C/'PREPARATION_BUILD.json.gz'),
        clean_resource_pin=pin(m.D/'CLEAN_296_RESOURCES.json.gz'),
        clean_resource_tool_pin=pin(m.D/'CLEAN_296_RESOURCES_TOOL_RETURN.json'),source_pins=sources,
        resource_values=dict(zip(m.VALUE_FIELDS,(8*2**30,500*2**20,60*2**30,40*2**30))),
        filesystem_free_bytes=80*2**30,retained_paths=dict.fromkeys(('export','build','candidate','control','backup'),{}),
        baseline_backup_bytes=1000,authorization_statement='Synthetic diagnostic-only authorization fixture.')
    return plan,prep


class FakeFunction:
    def __init__(self,*,bsd_bytes=136,task_error=errno.ESRCH):
        self.bsd_bytes=bsd_bytes;self.task_error=task_error;self.calls=[]

    def __call__(self,pid,flavor,arg,buffer,size):
        self.calls.append((pid,flavor,arg,size))
        if flavor==2:
            ctypes.set_errno(self.task_error);return 0
        value=m.observed.BSDInfo();value.pid=pid;value.ppid=10;value.pgid=10
        value.uid=value.ruid=501;value.start_sec=1000;value.start_usec=7;value.status=5
        ctypes.memmove(buffer,ctypes.byref(value),min(size,ctypes.sizeof(value)))
        ctypes.set_errno(0);return self.bsd_bytes


def library(**kwargs):
    return SimpleNamespace(proc_pidinfo=FakeFunction(**kwargs),proc_listpids=FakeFunction())


def measurement():
    bsd=m.bsd_read(library(),20);identity=m.bsd_identity(bsd,20)
    rows={};order=['bsd_before','task','kill0','ps','fd','bsd_after']
    for i,name in enumerate(order):
        rows[name]=dict(api=name,started_monotonic=100.+i,finished_monotonic=100.5+i,
                        ok=True,value=None,error=None)
    rows['bsd_before']['value']=copy.deepcopy(bsd);rows['bsd_after']['value']=copy.deepcopy(bsd)
    rows['task'].update(ok=False,error=dict(type='ProcessLookupError',message='original TASKALLINFO failed',errno=errno.ESRCH),
        raw_calls=[dict(api='proc_pidinfo',pid=20,flavor=2,requested_bytes=232,returned_bytes=0,errno=errno.ESRCH,raw_hex='00'*232)])
    rows['ps']['value']=[(20,10,10,0)]
    rows['fd'].update(ok=False,error=dict(type='Refusal',message='original FD query refused',errno=None))
    return dict(pid=20,identity=list(identity),sequence=order,**rows),identity


class PlanTests(unittest.TestCase):
    def test_actual_terminal_may_span_one_consistent_polled_session(self):
        value={'status':'PASS','integer':1793576306386169758};raw=json.dumps(value)
        tool={'calls':[{'session_id':77,'output':raw[:9]}, {'session_id':77,'output':raw[9:17]},
                       {'exit_code':0,'output':raw[17:]}]}
        self.assertEqual(m.strict_tool(tool),value)
        for kind in ('session','early-completion','terminal-pending'):
            bad=copy.deepcopy(tool)
            if kind=='session':bad['calls'][1]['session_id']=78
            elif kind=='early-completion':bad['calls'][0]['exit_code']=0
            else:bad['calls'][-1]['session_id']=77
            with self.subTest(kind=kind),self.assertRaises(m.Refusal):m.strict_tool(bad)

    def test_template_is_exact_298_diagnostic_sources_without_production_authority(self):
        value,prep=plan_fixture();self.assertIs(m.validate_plan(value,prep),value)
        self.assertEqual(value['source_count'],298)
        self.assertEqual(set(value['source_pins'])-set(prep['source_pins']),{str(m.D/n) for n in m.SOURCE_NAMES})
        self.assertEqual(value['limits'],dict(host_seconds=300,work_seconds=290,rss_bytes=512*2**20,threads=1,
            child_seconds=20,diagnostic_bytes=512*1024,backup_bytes=256*1024))
        for key in m.FALSE_FIELDS:self.assertIs(value[key],False)

    def test_unknown_source_old_identity_authority_or_expanded_limit_is_refused(self):
        for kind in ('extra','old','compact','authority','transport','limits','caps','scope','closure'):
            value,prep=plan_fixture()
            if kind=='extra':value['source_pins']['/synthetic/unknown.py']=pin('/synthetic/unknown.py')
            elif kind=='old':value['source_pins'][next(iter(prep['source_pins']))]['sha256']='f'*64
            elif kind=='compact':value['source_pins'][str(m.D/m.SOURCE_NAMES[0])].pop('identity')
            elif kind=='authority':value['diagnostic_authorized']=False
            elif kind=='transport':value['transport_started']=True
            elif kind=='limits':value['limits']['rss_bytes']+=1
            elif kind=='caps':value['caps']['source_bytes']+=1
            elif kind=='scope':value['scope']=str(m.C)
            else:value['source_closure_sha256']='0'*64
            if kind in ('extra','old','compact'):value['source_closure_sha256']=m.sha(value['source_pins'])
            with self.subTest(kind=kind),self.assertRaises(m.Refusal):m.validate_plan(value,prep)

    def test_only_literal_fixed_python_two_case_argv_is_allowed(self):
        value,prep=plan_fixture()
        self.assertEqual([row['case'] for row in value['jobs']],list(m.CASES))
        for row in value['jobs']:
            self.assertEqual(row['argv'][:5],['/synthetic/python','-B','-s','-S','-c'])
            self.assertEqual(row['argv'][5],m.CHILD)
            self.assertEqual(row['timeout_seconds'],20)
        for kind in ('compiler','code','case','order','cwd','timeout'):
            bad=copy.deepcopy(value)
            if kind=='compiler':bad['jobs'][0]['argv'][0]='/synthetic/fc'
            elif kind=='code':bad['jobs'][0]['argv'][5]='print(1)'
            elif kind=='case':bad['jobs'][0]['case']='transport'
            elif kind=='order':bad['jobs'].reverse()
            elif kind=='cwd':bad['jobs'][0]['cwd']=str(m.C)
            else:bad['jobs'][0]['timeout_seconds']=21
            with self.subTest(kind=kind),self.assertRaises(m.Refusal):m.validate_plan(bad,prep)

    def test_clean_receipt_requires_real_terminal_and_complete_old_scope(self):
        value,prep=plan_fixture();facts=dict(elapsed_seconds=1.,peak_rss_bytes=64*2**20)
        report=dict(source_count=296,root_count=225,source_pins=prep['source_pins'],
            forecast=dict(values=value['resource_values'],gates=dict.fromkeys(m.GATE_NAMES,True)),
            filesystem_free_bytes=value['filesystem_free_bytes'],budget=facts)
        end=dict(status=m.CLEAN_STATUS,report_pin=value['clean_resource_pin'],budget=facts)
        tool=dict(calls=[dict(exit_code=0,output=json.dumps(end))])
        m.validate_clean(value,prep,report,tool)
        for kind in ('exit','session','scope','gate','missing-gate','source','budget','pin'):
            r,t=copy.deepcopy(report),copy.deepcopy(tool)
            if kind=='exit':t['calls'][0]['exit_code']=True
            elif kind=='session':t['calls'][0]['session_id']=1
            elif kind=='scope':r['root_count']=221
            elif kind=='gate':r['forecast']['gates']['fresh']=False
            elif kind=='missing-gate':r['forecast']['gates'].pop('history')
            elif kind=='source':r['source_pins'].pop(next(iter(r['source_pins'])))
            elif kind=='budget':r['budget']['peak_rss_bytes']=512*2**20
            else:
                bad=copy.deepcopy(end);bad['report_pin']['sha256']='f'*64;t['calls'][0]['output']=json.dumps(bad)
            with self.subTest(kind=kind),self.assertRaises(m.Refusal):m.validate_clean(value,prep,r,t)

    def test_zero_exit_does_not_allow_extra_json_or_duplicate_tool_fields(self):
        for output in ('{}\n{}','{"status":1,"status":2}','{"a":NaN}'):
            with self.subTest(output=output),self.assertRaises((m.Refusal,ValueError)):
                m.strict_tool(dict(calls=[dict(exit_code=0,output=output)]))


class APIObservationTests(unittest.TestCase):
    def test_bsd_original_bytes_status_and_identity_are_preserved(self):
        lib=library();value=m.bsd_read(lib,20)
        self.assertEqual(lib.proc_pidinfo.calls,[(20,3,0,136)])
        self.assertEqual((value['returned_bytes'],value['errno'],value['fields']['status']),(136,0,5))
        self.assertEqual(len(value['raw_hex']),272)
        self.assertEqual(m.bsd_identity(value,20),(20,10,10,501,501,1000,7))

    def test_bsd_short_read_and_pid_substitution_are_not_a_confirmed_zombie(self):
        for value in (m.bsd_read(library(bsd_bytes=135),20),m.bsd_read(library(),21)):
            with self.assertRaises(m.Refusal):m.bsd_identity(value,20)

    def test_frozen_task_exception_and_raw_syscall_errno_survive_unmodified(self):
        for error in (errno.ESRCH,errno.EPERM):
            lib=library(task_error=error);check=mock.Mock()
            with self.subTest(error=error),mock.patch.object(ctypes,'CDLL',side_effect=AssertionError('native load')):
                result=m.task_observation(lib,20,check)
            self.assertFalse(result['ok']);self.assertEqual(result['error']['errno'],error)
            self.assertEqual(lib.proc_pidinfo.calls,[(20,2,0,232)])
            self.assertEqual(len(result['raw_calls']),1)
            raw=result['raw_calls'][0]
            self.assertEqual((raw['pid'],raw['returned_bytes'],raw['errno']),(20,0,error))
            self.assertEqual(len(raw['raw_hex']),464);check.assert_called_once_with()

    def test_capture_preserves_fd_refusal_but_never_swallows_owner_timeout(self):
        def denied():raise PermissionError(errno.EPERM,'original fd denial')
        value=m.capture('fd',denied)
        self.assertFalse(value['ok']);self.assertEqual(value['error']['errno'],errno.EPERM)
        self.assertEqual(value['error']['message'],'[Errno 1] original fd denial')
        def expired():raise TimeoutError('shared Host deadline')
        with self.assertRaises(TimeoutError):m.capture('fd',expired)


class MeasurementTests(unittest.TestCase):
    def test_held_zombie_contradiction_is_evidence_and_never_zero_rss_admission(self):
        value,identity=measurement();result=m.validate_measurement(value,pid=20,identity=identity)
        self.assertTrue(result['held_zombie_confirmed']);self.assertTrue(result['task_esrch_with_existing_pid'])
        self.assertTrue(result['measurement_complete']);self.assertFalse(result['fd_read_succeeded'])
        for key in ('production_adapter_admitted','zero_rss_fallback_validated','policy_changed','compiler_started','transport_started'):
            self.assertIs(result[key],False)

    def test_other_task_failure_is_not_relabelled_as_esrch(self):
        value,identity=measurement();value['task']['error']['errno']=errno.EPERM
        value['task']['raw_calls'][0]['errno']=errno.EPERM
        result=m.validate_measurement(value,pid=20,identity=identity)
        self.assertFalse(result['task_esrch_with_existing_pid']);self.assertFalse(result['production_adapter_admitted'])

    def test_two_stable_bsd_identity_boundaries_kill0_and_actual_ps_row_are_required(self):
        for kind in ('status','start','pid','kill0','ps-missing','ps-group','sequence','time','raw-task'):
            value,identity=measurement()
            if kind=='status':value['bsd_after']['value']['fields']['status']=2
            elif kind=='start':value['bsd_after']['value']['fields']['start_sec']+=1
            elif kind=='pid':value['bsd_after']['value']['fields']['pid']=21
            elif kind=='kill0':value['kill0'].update(ok=False,error={'errno':errno.ESRCH})
            elif kind=='ps-missing':value['ps']['value']=[]
            elif kind=='ps-group':value['ps']['value']=[(20,10,99,0)]
            elif kind=='sequence':value['sequence'].reverse()
            elif kind=='time':value['bsd_after']['started_monotonic']=99.
            else:value['task']['raw_calls'][0]['requested_bytes']=136
            with self.subTest(kind=kind),self.assertRaises(m.Refusal):m.validate_measurement(value,pid=20,identity=identity)


class SupervisorBoundaryTests(unittest.TestCase):
    def test_all_group_raw_wait_and_cleanup_paths_remain_frozen(self):
        for name in ('group','close_active','_close_active','recover_wrapper','emergency_cleanup','check','verify_tool'):
            with self.subTest(name=name):self.assertIs(getattr(m.Owner,name),getattr(m.s.Supervisor,name))
        self.assertNotIn('native_table',m.Owner.__dict__)

    def test_sample_and_table_always_use_original_ps_route(self):
        owner=object.__new__(m.Owner)
        with mock.patch.object(m.shared.Supervisor,'table',return_value=['ps']) as table, \
             mock.patch.object(m.s.Supervisor,'native_table',side_effect=AssertionError('candidate observation selected')):
            self.assertEqual(owner.table(123.),['ps']);table.assert_called_once_with(owner,123.)
        with mock.patch.object(m.shared.Supervisor,'sample',return_value='sampled') as sample:
            self.assertEqual(owner.sample(),'sampled');sample.assert_called_once_with(owner)

    def test_child_uses_only_fork_barriers_and_real_waitpid_not_waitid_or_transport(self):
        tree=ast.parse(m.CHILD)
        imports={alias.name for row in ast.walk(tree) if isinstance(row,ast.Import) for alias in row.names}
        self.assertEqual(imports,{'json','os','signal','sys','time'})
        calls={row.func.attr for row in ast.walk(tree) if isinstance(row,ast.Call) and isinstance(row.func,ast.Attribute)}
        self.assertIn('fork',calls);self.assertIn('waitpid',calls);self.assertNotIn('waitid',calls)
        self.assertNotIn('Popen',calls);self.assertNotIn('system',calls)
        self.assertIn('signal.alarm(17)',m.CHILD)


if __name__=='__main__':unittest.main()
