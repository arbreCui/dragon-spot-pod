"""Pure protocol/ledger regressions; no compiler, runtime or scientific writes."""
from __future__ import annotations

import copy
from contextlib import ExitStack
import io
import json
from pathlib import Path
import stat
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch, MagicMock

import a1b2a3_prefix_gc_resources as r


def fixture():
    sources = {f'/fixture/source{i:03}.py':dict(path=f'/fixture/source{i:03}.py',size_bytes=i,
                                             sha256='a'*64) for i in range(103)}
    base = dict(root_paths=[f'/fixture/root{i:03}' for i in range(162)],
        implementation_source_inventory_complete=True, new_source_pins=sources,
        pending_expected_source_paths=[], values=dict(projected_fresh_bytes=3500*r.MIB,
            projected_source_bytes=16*r.MIB, projected_history_bytes=40*2**30,
            projected_free_after_reserves_bytes=100*2**30))
    controls = {p:(i+1)*100 for i,p in enumerate(r.CONTROLS)}
    usage = r.zero_usage()
    report = dict(schema=r.RESOURCE_SCHEMA,status='MEASURED_NOT_ADMITTED',operation='probe',phase='before',
        owner_started=100.0,**r.common_fields(),source_pins=sources,
        inherited_resource_audit=base,root_paths=r.complete_roots(base),
        inherited_root_paths=r.inherited_roots(base),control_actual_bytes=controls,
        role_usage=usage,retired_path_observations={k:dict(path=p,state='ABSENT') for k,p in r.OLD_PATHS.items()},
        forecast=r.project_budget(base,controls),native_children_started=0,read_only=True,budget=budget(False))
    return copy.deepcopy(report)


def budget(worker=True):
    return dict(elapsed_seconds=5.0,worker_elapsed_seconds=4.0,peak_rss_bytes=20*r.MIB,
        threads=1,wall_cap_seconds=300,work_cap_seconds=290,rss_cap_bytes=512*r.MIB,
        worker_cap_seconds=20 if worker else None,finalization_only=False)


def audit():
    return dict(schema=r.AUDIT_SCHEMA,status='PASS_READONLY_RESOURCE_AUDIT',operation='probe',phase='before',
        owner_started=100.0,owner_pid=123,launch_pin=ep('PROBE_LAUNCH.json.gz'),resources=fixture(),budget=budget(),
        transport_started=False,initialization_started=False,execution_admitted=False)


def authorization():
    return dict(schema=r.AUTHORIZATION_SCHEMA,status='APPROVED_PREPARATION_ONLY',
                **copy.deepcopy(r.common_fields()),allowed_operations=list(r.ALLOWED_OPERATIONS),user_statement='This round 4.25 GiB / 96 MiB, continue GC comparison with conditional build and read-only checks.')


def ep(name):
    return dict(path=str(r.C/name),size_bytes=1,sha256='b'*64)


def preparation(operation='probe'):
    resources = fixture(); resources['phase'] = 'prepare'
    resources['status'] = 'PASS_PREPARATION_RESOURCES'
    sources = resources['source_pins']
    tools = {k:dict(path='/tools/'+k,size_bytes=1,sha256='c'*64) for k in
             ('fc','cc','cpp','make','ar','otool','install_name_tool','codesign','xcrun','ps','python')}
    aliases = {k:v['path'] for k,v in tools.items()}
    tests = dict(schema=r.TEST_SCHEMA,status='PASS',tests=400,failures=0,errors=0,skipped=0,
        modules=list(r.TEST_MODULES),source_pins=sources,budget=budget(False),
        transport_started=False,compiler_started=False)
    trp, ttp, ap, rp = map(ep, ('TESTS.json.gz','TESTS_TOOL_RETURN.json','RESOURCE_AUTHORIZATION.json.gz','RESOURCES_PROBE.json.gz'))
    tool = dict(calls=[dict(exit_code=0,output=json.dumps(dict(status='PASS',report_pin=trp)))])
    regression = dict(report_pin=trp,tool_return_pin=ttp,tests=400)
    resources.update(authorization_checked=True,authorization_pin=ap,regression=regression,
                     tool_pins=tools,tool_aliases=aliases)
    receipt = dict(schema=r.PREPARATION_SCHEMA,status='PASS_PREPARATION_ONLY',operation='probe',**copy.deepcopy(r.common_fields()),
        source_manifest_sha256='d'*64,source_pins=sources,tool_pins=tools,tool_aliases=aliases,
        resource_report_pin=rp,authorization_pin=ap,regression=regression,owner_started=100.0,
        measured=resources['forecast'])
    docs = {str(r.C/'RESOURCE_AUTHORIZATION.json.gz'):(authorization(),ap),
            str(r.C/'RESOURCES_PROBE.json.gz'):(resources,rp),str(r.C/'TESTS.json.gz'):(tests,trp),
            str(r.C/'TESTS_TOOL_RETURN.json'):(tool,ttp)}
    if operation == 'build':
        oldpath = str(r.operation_path('RESOURCES','probe'))
        newpath = str(r.operation_path('RESOURCES','build'))
        resources['operation'] = receipt['operation'] = 'build'
        rp['path'] = newpath
        docs[newpath] = docs.pop(oldpath)
        qp = ep('GC_QUALIFICATION.json.gz')
        receipt['gc_qualification_pin'] = resources['gc_qualification_pin'] = qp
        qualification = dict(status='PASS_GC5_OBJECT_EQUIVALENCE_NO_TRANSPORT',source_pins=sources)
        docs[str(r.C/'GC_QUALIFICATION.json.gz')] = (qualification,qp)
    return copy.deepcopy(receipt),copy.deepcopy(docs)


def evidence_mocks(docs):
    stack=ExitStack()
    stack.enter_context(patch.object(r,'read',side_effect=lambda p,c:docs[str(p)]))
    stack.enter_context(patch.object(r,'verify'))
    stack.enter_context(patch.object(r,'assert_retired_paths_absent'))
    return stack


class LedgerTests(unittest.TestCase):
    def test_all_173_previous_roots_and_four_new_roots_survive(self):
        report=fixture();self.assertEqual(len(report['root_paths']),177)
        self.assertEqual(report['root_paths'][:173],report['inherited_root_paths'])
        self.assertEqual(set(report['root_paths'][173:]),set(r.PATHS.values()))

    def test_exact_increment_preserves_all_old_reserves(self):
        report=fixture();base=report['inherited_resource_audit']['values'];f=report['forecast']
        self.assertEqual(f['projected_fresh_bytes']-base['projected_fresh_bytes'],733*r.MIB)
        self.assertEqual(f['projected_source_bytes']-base['projected_source_bytes'],79*r.MIB)
        self.assertEqual(f['projected_history_bytes']-base['projected_history_bytes'],1501*r.MIB)
        self.assertEqual(f['complete_six_control_reserve_bytes'],13*r.MIB)
        self.assertEqual(f['complete_directory_reserve_bytes'],640*r.MIB)
        self.assertEqual(f['additional_source_disk_reserve_bytes'],80*r.MIB)
        self.assertEqual(f['additional_fresh_cap_history_free_reserve_bytes'],768*r.MIB)
        self.assertTrue(f['old_future_outputs_not_reused'])

    def test_control_actual_plus_remainder_is_always_full_thirteen_mib(self):
        a=fixture();b=copy.deepcopy(a);b['control_actual_bytes'][str(r.C)]+=10000
        f=r.project_budget(b['inherited_resource_audit'],b['control_actual_bytes'])
        self.assertEqual(f['projected_fresh_bytes'],a['forecast']['projected_fresh_bytes'])
        self.assertEqual(f['projected_free_after_reserves_bytes']-a['forecast']['projected_free_after_reserves_bytes'],10000)
        self.assertEqual(f['control_actual_bytes']+f['control_remaining_bytes'],13*r.MIB)

    def test_physical_build_growth_consumes_same_reserve_not_second_tree(self):
        a=fixture();usage=r.zero_usage();usage['build']=dict(bytes=10*r.MIB,source_bytes=r.MIB,files=3)
        f=r.project_budget(a['inherited_resource_audit'],a['control_actual_bytes'],role_usage=usage)
        self.assertEqual(f['projected_fresh_bytes'],a['forecast']['projected_fresh_bytes'])
        self.assertEqual(f['projected_source_bytes'],a['forecast']['projected_source_bytes'])
        self.assertEqual(f['projected_free_after_reserves_bytes']-a['forecast']['projected_free_after_reserves_bytes'],10*r.MIB)
        self.assertEqual(f['directory_actual_bytes']+f['directory_remaining_bytes'],640*r.MIB)

    def test_missing_or_oversized_any_old_control_is_refused(self):
        a=fixture()
        for path in r.CONTROLS:
            with self.subTest(path=path):
                x=dict(a['control_actual_bytes']);del x[path]
                with self.assertRaises(ValueError):r.project_budget(a['inherited_resource_audit'],x)
                x=dict(a['control_actual_bytes']);x[path]=r.CONTROL_ENVELOPES[path]
                with self.assertRaises(ValueError):r.project_budget(a['inherited_resource_audit'],x)

    def test_bool_negative_and_fractional_control_charge_refused(self):
        a=fixture()
        for value in (True,-1,1.5):
            x=dict(a['control_actual_bytes']);x[str(r.C)]=value
            with self.subTest(value=value),self.assertRaises(ValueError):r.project_budget(a['inherited_resource_audit'],x)

    def test_original_root_omission_duplicate_or_incomplete_inventory_refused(self):
        a=fixture()
        for mode in ('missing','duplicate','incomplete'):
            b=copy.deepcopy(a['inherited_resource_audit'])
            if mode=='missing':b['root_paths'].pop()
            elif mode=='duplicate':b['root_paths'][-1]=b['root_paths'][0]
            else:b['implementation_source_inventory_complete']=False
            with self.subTest(mode=mode),self.assertRaises(ValueError):r.project_budget(b,a['control_actual_bytes'])

    def test_nested_old_root_cannot_hide_new_control_or_tree(self):
        a=fixture();a['inherited_resource_audit']['root_paths'][0]=str(r.ART)
        with self.assertRaises(ValueError):r.project_budget(a['inherited_resource_audit'],a['control_actual_bytes'])

    def test_role_physical_source_and_unknown_role_fail_closed(self):
        for kind in r.ROLES:
            for key,value in (('bytes',r.ROLE_BYTES[kind]+1),('source_bytes',r.SOURCE_ENVELOPES[kind]+1)):
                u=r.zero_usage();u[kind]['bytes']=min(value,r.ROLE_BYTES[kind]);u[kind][key]=value
                with self.subTest(kind=kind,key=key),self.assertRaises(ValueError):r.validate_usage(u)
        u=r.zero_usage();u['extra']=u['build']
        with self.assertRaises(ValueError):r.validate_usage(u)

    def test_nonfinite_negative_or_bool_base_refused(self):
        a=fixture()
        for key in a['inherited_resource_audit']['values']:
            for value in (True,-1,float('nan'),float('inf')):
                b=copy.deepcopy(a['inherited_resource_audit']);b['values'][key]=value
                with self.subTest(key=key,value=value),self.assertRaises(ValueError):r.project_budget(b,a['control_actual_bytes'])

    def test_recomputed_source_cap_stays_closed(self):
        a=fixture();a['inherited_resource_audit']['values']['projected_source_bytes']=20*r.MIB
        f=r.project_budget(a['inherited_resource_audit'],a['control_actual_bytes'])
        self.assertFalse(f['gates']['source'])

    def test_retired_07_and_08_trios_remain_independent_of_three_active_roles(self):
        self.assertEqual(set(r.OLD_PATHS),{f'{n}.{k}' for n in ('07','08') for k in r.ROLES})
        self.assertTrue(set(r.OLD_PATHS.values()).isdisjoint(r.PATHS.values()))
        self.assertEqual(len(r.CONTROLS),6)
        self.assertEqual(len(set(r.CONTROLS)),6)
        self.assertEqual(r.CONTROL_ENVELOPES[str(r.C)],3*r.MIB)
        self.assertEqual({r.CONTROL_ENVELOPES[p] for p in r.CONTROLS if p!=str(r.C)},{2*r.MIB})
        self.assertEqual(set(r.zero_usage()),set(r.ROLES))

    def test_new_control_may_use_its_own_three_mib_without_lending_to_old_controls(self):
        a=fixture();amounts=dict(a['control_actual_bytes']);amounts[str(r.C)]=3*r.MIB-1
        value=r.project_budget(a['inherited_resource_audit'],amounts)
        self.assertEqual(value['complete_six_control_reserve_bytes'],13*r.MIB)
        for old in r.inherited.CONTROLS:
            changed=dict(amounts);changed[old]=2*r.MIB
            with self.subTest(old=old),self.assertRaises(ValueError):
                r.project_budget(a['inherited_resource_audit'],changed)

    def test_one_retired_root_reappearing_refuses_each_attempt_and_role(self):
        for path in r.OLD_PATHS.values():
            with self.subTest(path=path),patch.object(r.previous,'safe',side_effect=lambda p:Path(p)),\
                 patch.object(r.os.path,'lexists',side_effect=lambda p:p==path),self.assertRaises(ValueError):
                r.assert_retired_paths_absent()

    def test_replacing_current_source_inventory_does_not_relax_cap(self):
        a=fixture()
        for caps in ({**r.CAPS,'fresh_bytes':r.CAPS['fresh_bytes']+1},
                     {**r.CAPS,'source_bytes':r.CAPS['source_bytes']+1},
                     {**r.CAPS,'source_bytes':True}):
            with self.subTest(caps=caps),self.assertRaises(ValueError):
                r.project_budget(a['inherited_resource_audit'],a['control_actual_bytes'],caps=caps)


class ProtocolTests(unittest.TestCase):
    def test_precise_authorization_accepts_new_scope_only(self):
        self.assertIs(r.validate_authorization(authorization()).get('transport_authorized'),False)

    def test_old_caps_scope_extra_fields_and_bool_limits_refused(self):
        changes=[lambda a:a.update(scope=str(r.previous.C)),lambda a:a.update(unrecognized=True),
                 lambda a:a['resource_caps'].update(source_bytes=16*r.MIB),
                 lambda a:a['limits'].update(threads=True),lambda a:a.update(transport_authorized=0),
                 lambda a:a['slot_policy'].update(original_162_reserves_retained=False),
                 lambda a:a.update(user_statement=' ')]
        for change in changes:
            a=authorization();change(a)
            with self.subTest(change=change),self.assertRaises(ValueError):r.validate_authorization(a)

    def test_successful_resource_report_recomputes_exact_forecast(self):
        a=fixture();self.assertIs(r.validate_resources(a,operation='probe',phase='before',owner_started=100.0,source_pins=a['source_pins']),a)

    def test_resource_wrong_owner_phase_source_or_readonly_flags_refused(self):
        for change in (lambda a:a.update(owner_started=101),lambda a:a.update(phase='after'),
                       lambda a:a.update(read_only=False),lambda a:a.update(native_children_started=False),
                       lambda a:a['source_pins'].pop(next(iter(a['source_pins']))),
                       lambda a:a.update(execution_admitted=True)):
            a=fixture();sources=copy.deepcopy(a['source_pins']);change(a)
            with self.subTest(change=change),self.assertRaises(ValueError):r.validate_resources(a,operation='probe',phase='before',owner_started=100,source_pins=sources)

    def test_resource_retired_present_missing_root_or_altered_forecast_refused(self):
        changes=(lambda a:a['retired_path_observations']['08.build'].update(state='PRESENT'),
                 lambda a:a['root_paths'].pop(),lambda a:a['inherited_root_paths'].pop(),
                 lambda a:a['forecast'].update(projected_fresh_bytes=0),
                 lambda a:a['inherited_resource_audit']['new_source_pins'].pop(next(iter(a['source_pins']))))
        for change in changes:
            a=fixture();sources=copy.deepcopy(a['source_pins']);change(a)
            with self.subTest(change=change),self.assertRaises(ValueError):r.validate_resources(a,operation='probe',phase='before',owner_started=100,source_pins=sources)

    def test_audit_has_exact_owner_clock_and_full_source_closure(self):
        a=audit();self.assertIs(r.validate_audit_report(a,'before',100,a['resources']['source_pins'],operation='probe'),a['resources'])

    def test_worker_budget_deadline_rss_threads_and_boolean_caps_rejected(self):
        for key,value in (('elapsed_seconds',290),('elapsed_seconds',float('nan')),
                          ('worker_elapsed_seconds',20),('worker_elapsed_seconds',-1),
                          ('worker_cap_seconds',True),('peak_rss_bytes',512*r.MIB),('threads',True),
                          ('wall_cap_seconds',301),('work_cap_seconds',300)):
            a=audit();a['budget'][key]=value
            with self.subTest(key=key,value=value),self.assertRaises(ValueError):r.validate_audit_report(a,'before',100,a['resources']['source_pins'],operation='probe')

    def test_audit_execution_or_initialization_cannot_be_admitted(self):
        for key in ('transport_started','initialization_started','execution_admitted'):
            a=audit();a[key]=True
            with self.subTest(key=key),self.assertRaises(ValueError):r.validate_audit_report(a,'before',100,a['resources']['source_pins'],operation='probe')

    def test_owner_clock_is_not_reset(self):
        with patch.object(r.time,'monotonic',return_value=389.9):self.assertEqual(r.owner_clock(100),100)
        for value in (True,float('nan'),float('inf'),-1,401,100):
            with patch.object(r.time,'monotonic',return_value=400),self.subTest(value=value),self.assertRaises(ValueError):r.owner_clock(value)

    def test_only_after_audit_can_cross_290_using_same_clock(self):
        a=audit();a['phase']='after';a['resources']['phase']='after'
        for value in (a['budget'],a['resources']['budget']):
            value.update(elapsed_seconds=299.5,finalization_only=True)
        self.assertIs(r.validate_audit_report(a,'after',100,a['resources']['source_pins'],operation='probe'),a['resources'])
        with patch.object(r.time,'monotonic',return_value=399.5):
            self.assertEqual(r.owner_clock(100,finalization_only=True),100)

    def test_before_and_prepare_cannot_claim_after_budget(self):
        for phase in ('before','prepare'):
            a=fixture();a['phase']=phase;a['budget'].update(elapsed_seconds=291,finalization_only=True)
            with self.subTest(phase=phase),self.assertRaises(ValueError):
                r.validate_resources(a,operation='probe',phase=phase,owner_started=100,source_pins=a['source_pins'])
            with patch.object(r.time,'monotonic',return_value=391),\
                 patch.object(r,'current_sources',side_effect=AssertionError('must fail before scanning')),\
                 self.assertRaises(ValueError):r.full_resources(operation='probe',phase=phase,owner_started=100)

    def test_after_still_refuses_300_seconds_and_20_second_worker(self):
        for field,value in (('elapsed_seconds',300),('worker_elapsed_seconds',20)):
            a=audit();a['phase']='after';a['resources']['phase']='after'
            for b in (a['budget'],a['resources']['budget']):b.update(elapsed_seconds=299,finalization_only=True)
            a['budget'][field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):
                r.validate_audit_report(a,'after',100,a['resources']['source_pins'],operation='probe')
        with patch.object(r.time,'monotonic',return_value=400),self.assertRaises(ValueError):
            r.owner_clock(100,finalization_only=True)

    def test_finalization_flag_requires_a_worker_and_real_bool(self):
        with self.assertRaises(ValueError):r.Budget(100,worker=False,finalization_only=True)
        with self.assertRaises(ValueError):r.owner_clock(100,finalization_only=1)
        a=budget();a['finalization_only']=0
        with self.assertRaises(ValueError):r.validate_budget(a)

    def test_process_audit_hook_denies_execution_and_signals(self):
        for event in ('subprocess.Popen','os.system','os.fork','os.forkpty','os.posix_spawn','os.exec','os.kill','os.killpg'):
            with self.subTest(event=event),self.assertRaises(ValueError):r.no_process(event,())
        r.no_process('open',())

    def test_new_audit_paths_are_fixed_and_phase_is_strict(self):
        self.assertEqual(r.audit_report_path('probe','after'),r.C/'RESOURCE_AUDIT_PROBE_AFTER.json.gz')
        self.assertEqual(r.audit_workspace('probe','before'),r.C/'resource-audit-probe-before')
        with self.assertRaises(ValueError):r.audit_report_path('probe','../before')

    def test_probe_and_build_evidence_paths_and_schema_are_distinct(self):
        for operation in r.OPERATIONS:
            for stem in ('PREPARATION','RESOURCES'):
                self.assertEqual(r.operation_path(stem,operation),r.C/(stem+'_'+operation.upper()+'.json.gz'))
            self.assertEqual(r.launch_path(operation),r.C/(operation.upper()+'_LAUNCH.json.gz'))
            self.assertEqual(r.audit_report_path(operation,'after'),r.C/('RESOURCE_AUDIT_'+operation.upper()+'_AFTER.json.gz'))
        self.assertEqual(r.LAUNCH_SCHEMAS['build'],'SPOT_PREFIX_LOWMEM_BUILD_LAUNCH_V1')
        self.assertNotEqual(r.LAUNCH_SCHEMAS['build'],r.LAUNCH_SCHEMAS['probe'])
        for operation in (None,True,'../probe','unqualified-build'):
            with self.subTest(operation=operation),self.assertRaises(ValueError):r.operation_path('RESOURCES',operation)

    def test_same_budget_does_not_authorize_cross_operation_resources_or_audits(self):
        a=fixture()
        with self.assertRaises(ValueError):r.validate_resources(a,operation='build',phase='before',owner_started=100,source_pins=a['source_pins'])
        b=audit()
        with self.assertRaises(ValueError):r.validate_audit_report(b,'before',100,b['resources']['source_pins'],operation='build')

    def test_authorization_requires_probe_then_qualified_build_scope(self):
        for value in (['probe'],['probe','build'],['qualified-build','probe'],True):
            a=authorization();a['allowed_operations']=value
            with self.subTest(value=value),self.assertRaises(ValueError):r.validate_authorization(a)


class CurrentEvidenceTests(unittest.TestCase):
    def test_old_role_absence_is_explicit_and_reappearance_refused(self):
        with patch.object(r.previous,'safe',side_effect=lambda x:Path(x)),patch.object(r.os.path,'lexists',return_value=False):
            self.assertEqual(set(r.assert_retired_paths_absent()),set(r.OLD_PATHS))
        with patch.object(r.previous,'safe',side_effect=lambda x:Path(x)),patch.object(r.os.path,'lexists',side_effect=lambda x:x==r.OLD_PATHS['08.build']):
            with self.assertRaises(ValueError):r.assert_retired_paths_absent()

    def test_retired_permission_error_never_means_absent(self):
        with patch.object(r.previous,'safe',side_effect=PermissionError('unreadable')):
            with self.assertRaises(PermissionError):r.assert_retired_paths_absent()

    def test_frozen_95_source_closure_and_eight_new_files_are_required(self):
        old={f'/fixture/old{i}.py':dict(path=f'/fixture/old{i}.py') for i in range(95)}
        report=dict(status='MEASURED_NOT_ADMITTED',source_pins=old)
        with patch.object(r,'read',return_value=(report,dict(sha256=r.OLD_REPORT_SHA))),\
             patch.object(r.inherited,'current_sources',return_value=(old,{})),\
             patch.object(r,'pin',side_effect=lambda p,c:dict(path=str(p))):
            got,_=r.current_sources()
        self.assertEqual(len(got),103)
        self.assertEqual({p:got[p] for p in old},old)
        for name in r.NEW_SOURCE_NAMES:self.assertIn(str(r.ROOT/name),got)

    def test_changed_frozen_resource_anchor_is_refused(self):
        with patch.object(r,'read',return_value=({'status':'MEASURED_NOT_ADMITTED'},dict(sha256='x'*64))):
            with self.assertRaises(ValueError):r.current_sources()

    def test_any_changed_or_missing_frozen_source_is_refused(self):
        old={f'/fixture/old{i}.py':dict(path=f'/fixture/old{i}.py',sha256='a'*64) for i in range(95)}
        report=dict(status='MEASURED_NOT_ADMITTED',source_pins=old)
        for remove in (False,True):
            changed=copy.deepcopy(old)
            if remove:changed.pop(next(iter(changed)))
            else:changed[next(iter(changed))]['sha256']='b'*64
            with self.subTest(remove=remove),patch.object(r,'read',return_value=(report,dict(sha256=r.OLD_REPORT_SHA))),\
                 patch.object(r.inherited,'current_sources',return_value=(changed,{})),\
                 patch.object(r,'pin') as newpin,self.assertRaises(ValueError):r.current_sources()
            newpin.assert_not_called()

    def test_light_preparation_checks_actual_terminal_and_pins_without_global_scan(self):
        receipt,docs=preparation()
        with patch.object(r,'read',side_effect=lambda p,c:docs[str(p)]),patch.object(r,'verify'),\
             patch.object(r,'assert_retired_paths_absent'),patch.object(r,'current_sources',side_effect=AssertionError('no global scan')):
            self.assertIs(r.validate_preparation_evidence(receipt),receipt)

    def test_historical_preparation_clock_does_not_expire_future_builds(self):
        receipt,docs=preparation()
        with patch.object(r,'read',side_effect=lambda p,c:docs[str(p)]),patch.object(r,'verify'),\
             patch.object(r,'assert_retired_paths_absent'),patch.object(r.time,'monotonic',return_value=100000):
            self.assertIs(r.validate_preparation_evidence(receipt),receipt)

    def test_light_preparation_refuses_unclosed_regression(self):
        receipt,docs=preparation();docs[str(r.C/'TESTS_TOOL_RETURN.json')][0]['calls'][-1]['session_id']=11
        with patch.object(r,'read',side_effect=lambda p,c:docs[str(p)]),patch.object(r,'verify'),\
             patch.object(r,'assert_retired_paths_absent'),self.assertRaises(ValueError):r.validate_preparation_evidence(receipt)

    def test_light_preparation_refuses_changed_resource_forecast(self):
        receipt,docs=preparation();docs[str(r.C/'RESOURCES_PROBE.json.gz')][0]['forecast']['projected_fresh_bytes']-=1
        with patch.object(r,'read',side_effect=lambda p,c:docs[str(p)]),patch.object(r,'verify'),\
             patch.object(r,'assert_retired_paths_absent'),self.assertRaises(ValueError):r.validate_preparation_evidence(receipt)

    def test_omitting_any_previous_regression_module_is_refused(self):
        receipt,docs=preparation();report,rp=docs[str(r.C/'TESTS.json.gz')];tool,_=docs[str(r.C/'TESTS_TOOL_RETURN.json')]
        for module in r.TEST_MODULES:
            changed=copy.deepcopy(report);changed['modules'].remove(module)
            with self.subTest(module=module),self.assertRaises(ValueError):r.validate_test_evidence(changed,tool,rp,receipt['source_pins'])

    def test_preparation_scope_and_tool_coverage_are_not_optional(self):
        for change in (lambda a:a['tool_pins'].pop('cpp'),lambda a:a['tool_aliases'].pop('ps'),
                       lambda a:a.update(scope=str(r.previous.C)),lambda a:a.update(owner_started=True)):
            receipt,_=preparation();change(receipt)
            with self.subTest(change=change),self.assertRaises(ValueError):r.validate_preparation_shape(receipt)

    def test_build_requires_qualification_in_exact_shape_while_probe_cannot_claim_it(self):
        build,_=preparation('build');self.assertIs(r.validate_preparation_shape(build),build)
        del build['gc_qualification_pin']
        with self.assertRaises(ValueError):r.validate_preparation_shape(build)
        probe,_=preparation();probe['gc_qualification_pin']=ep('GC_QUALIFICATION.json.gz')
        with self.assertRaises(ValueError):r.validate_preparation_shape(probe)

    def test_probe_evidence_never_calls_qualification_and_cannot_recurse(self):
        receipt,docs=preparation()
        with evidence_mocks(docs),patch.object(r,'qualified_gc',side_effect=AssertionError('probe must never qualify')):
            self.assertIs(r.validate_preparation_evidence(receipt),receipt)

    def test_build_evidence_always_calls_single_authority_qualification(self):
        receipt,docs=preparation('build');qualification=docs[str(r.C/'GC_QUALIFICATION.json.gz')][0]
        with evidence_mocks(docs),patch.object(r,'validate_gc_qualification',return_value=qualification) as validate:
            self.assertIs(r.validate_preparation_evidence(receipt),receipt)
        validate.assert_called_once()
        self.assertEqual(validate.call_args.args[0],qualification)

    def test_qualification_failure_remains_failure_despite_resource_pass(self):
        receipt,docs=preparation('build')
        with evidence_mocks(docs),patch.object(r,'validate_gc_qualification',side_effect=ValueError('actual tool not closed')),\
             self.assertRaises(ValueError):r.validate_preparation_evidence(receipt)

    def test_build_refuses_qualification_pin_source_or_resource_disagreement(self):
        for kind in ('receipt-pin','resource-pin','source'):
            receipt,docs=preparation('build');qualification=docs[str(r.C/'GC_QUALIFICATION.json.gz')][0]
            if kind=='receipt-pin':receipt['gc_qualification_pin']['sha256']='z'*64
            elif kind=='resource-pin':docs[str(r.operation_path('RESOURCES','build'))][0]['gc_qualification_pin']['sha256']='z'*64
            else:qualification['source_pins'].pop(next(iter(qualification['source_pins'])))
            with self.subTest(kind=kind),evidence_mocks(docs),patch.object(r,'validate_gc_qualification',return_value=qualification),\
                 self.assertRaises(ValueError):r.validate_preparation_evidence(receipt)

    def test_qualification_delegate_uses_binding_v4_and_propagates_result(self):
        authority=SimpleNamespace(validate_gc_qualification=MagicMock(return_value={'checked':True}))
        value={'fixture':1};check=MagicMock()
        with patch.dict(sys.modules,{'a1b2a3_prefix_control_binding_v4':authority}):
            self.assertEqual(r.validate_gc_qualification(value,check),{'checked':True})
        authority.validate_gc_qualification.assert_called_once_with(value,check)

    def test_probe_adapter_entry_rejects_build_before_full_validation(self):
        build,_=preparation('build')
        with patch.object(r,'validate_preparation_receipt') as validate,self.assertRaises(ValueError):
            r.validate_probe_preparation_receipt(build)
        validate.assert_not_called()

    def test_probe_adapter_entry_calls_complete_receipt_validation(self):
        probe,_=preparation();check=MagicMock()
        with patch.object(r,'validate_preparation_receipt',return_value=probe) as validate:
            self.assertIs(r.validate_probe_preparation_receipt(probe,check),probe)
        validate.assert_called_once_with(probe,check)


class FakeFile:
    def __init__(self, name, size=8, *, mode=stat.S_IFREG|0o644, links=1):
        self.name=name;self.suffix=Path(name).suffix
        self.info=SimpleNamespace(st_dev=1,st_ino=2,st_mode=mode,st_nlink=links,
            st_size=size,st_mtime_ns=1,st_ctime_ns=1)
    def lstat(self):return self.info
    def relative_to(self, root):return Path(self.name)


class FakeRoot:
    def __init__(self, files=()):self.files=files
    def exists(self):return bool(self.files)
    def is_dir(self):return True
    def rglob(self, pattern):return iter(self.files)


class ClassificationTests(unittest.TestCase):
    def scan(self, file, binary):
        with patch.object(r.previous,'safe',side_effect=lambda p:FakeRoot([file]) if p==r.PATHS['build'] else FakeRoot()),\
             patch.object(r.previous,'binary_content',return_value=binary):
            return r.scan_roles()['build']

    def test_unknown_binary_is_conservatively_counted_as_source(self):
        self.assertEqual(self.scan(FakeFile('unclassified.bin'),True)['source_bytes'],8)

    def test_object_extension_alone_cannot_avoid_source_charge(self):
        self.assertEqual(self.scan(FakeFile('fake.o'),False)['source_bytes'],8)

    def test_recognized_object_binary_avoids_only_source_subset(self):
        self.assertEqual(self.scan(FakeFile('legitimate.o'),True),dict(bytes=8,source_bytes=0,files=1))

    def test_symlink_hardlink_and_special_node_are_refused(self):
        for item in (FakeFile('a.o',mode=stat.S_IFLNK|0o777),FakeFile('a.o',links=2),
                     FakeFile('pipe',mode=stat.S_IFIFO|0o600)):
            with self.subTest(item=item),self.assertRaises(ValueError):self.scan(item,True)

    def test_boundary_file_disappearance_or_permission_error_is_not_zero(self):
        for error in (FileNotFoundError('gone'),PermissionError('blocked')):
            item=FakeFile('a.o')
            with patch.object(item,'lstat',side_effect=error),self.subTest(error=error),self.assertRaises(type(error)):
                self.scan(item,True)

    def test_source_growth_cannot_hide_inside_large_physical_build_cap(self):
        with self.assertRaises(ValueError):self.scan(FakeFile('log.txt',size=32*r.MIB+1),False)


class LaunchTests(unittest.TestCase):
    def launch(self):
        return dict(schema=r.LAUNCH_SCHEMAS['probe'],operation='probe',owner_started=300.0,owner_pid=123,
            preparation_pin=ep('PREPARATION_PROBE.json.gz'),limits=copy.deepcopy(r.LIMITS),
            paths=copy.deepcopy(r.PATHS),transport_started=False)

    def test_launch_binds_actual_build_clock_pid_and_preparation(self):
        a=self.launch()
        self.assertIs(r.validate_launch(a,operation='probe',owner_started=300,owner_pid=123,preparation_pin=ep('PREPARATION_PROBE.json.gz')),a)

    def test_old_preparation_clock_wrong_pid_scope_or_bool_is_refused(self):
        for change in (lambda a:a.update(owner_started=100),lambda a:a.update(owner_pid=124),
                       lambda a:a.update(owner_pid=True),lambda a:a.update(transport_started=0),
                       lambda a:a['limits'].update(host_seconds=301),
                       lambda a:a['preparation_pin'].update(path=str(r.previous.C/'PREPARATION_07.json.gz'))):
            a=self.launch();change(a)
            with self.subTest(change=change),self.assertRaises(ValueError):
                r.validate_launch(a,operation='probe',owner_started=300,owner_pid=123,preparation_pin=ep('PREPARATION_PROBE.json.gz'))

    def test_read_launch_requires_direct_actual_parent(self):
        receipt,_=preparation();a=self.launch()
        with patch.object(r,'read',side_effect=[(a,ep('PROBE_LAUNCH.json.gz')),(receipt,ep('PREPARATION_PROBE.json.gz'))]),\
             patch.object(r.os,'getppid',return_value=124),patch.object(r,'validate_preparation_evidence'),\
             self.assertRaises(ValueError):r.read_launch(lambda:None,operation='probe',owner_started=300)

    def test_audit_without_persistent_launch_pin_is_refused(self):
        a=audit();del a['launch_pin']
        with self.assertRaises(ValueError):r.validate_audit_report(a,'before',100,a['resources']['source_pins'],operation='probe')

    def test_build_claim_cannot_be_used_for_probe_or_probe_for_build(self):
        a=self.launch()
        with self.assertRaises(ValueError):r.validate_launch(a,operation='build',owner_started=300)
        a['operation']='build';a['schema']=r.LAUNCH_SCHEMAS['build']
        a['preparation_pin']=ep('PREPARATION_BUILD.json.gz')
        self.assertIs(r.validate_launch(a,operation='build',owner_started=300,owner_pid=123),a)
        with self.assertRaises(ValueError):r.validate_launch(a,operation='probe',owner_started=300)


class AuditWorkerTests(unittest.TestCase):
    def test_stdout_links_exact_report_operation_claim_and_live_resource_boundary(self):
        report=fixture();prep,_=preparation();launch=dict(owner_pid=123)
        report['inherited_resource_audit'].update(filesystem_free_bytes=123456789,baseline_open_unlinked_bytes=17)
        b=SimpleNamespace(started=100,finalization_only=False,check=MagicMock(),facts=lambda:budget())
        captured=io.StringIO();published=[]
        def save(path,value,check):
            published.append((path,copy.deepcopy(value)))
            return ep(path.name)
        with patch.object(r.sys,'addaudithook') as hook,patch.object(r,'read_launch',return_value=(launch,ep('PROBE_LAUNCH.json.gz'),prep)),\
             patch.object(r,'full_resources',return_value=report) as measured,patch.object(r,'publish',side_effect=save),\
             patch('sys.stdout',captured):
            self.assertEqual(r.audit_worker('probe','before',b),0)
        summary=json.loads(captured.getvalue());self.assertEqual(summary['operation'],'probe')
        self.assertEqual(summary['report_pin'],ep('RESOURCE_AUDIT_PROBE_BEFORE.json.gz'))
        self.assertEqual(summary['launch_pin'],ep('PROBE_LAUNCH.json.gz'))
        self.assertEqual(summary['owner_pid'],123)
        self.assertEqual(summary['filesystem_free_bytes'],123456789)
        self.assertEqual(summary['active_owned_bytes'],report['control_actual_bytes'][str(r.C)])
        self.assertEqual(summary['baseline_open_unlinked_bytes'],17)
        self.assertEqual(summary['forecast'],published[0][1]['resources']['forecast'])
        self.assertEqual(published[0][0],r.audit_report_path('probe','before'))
        measured.assert_called_once_with(b.check,operation='probe',phase='before',owner_started=100)
        hook.assert_called_once_with(r.no_process)

    def test_audit_worker_refuses_phase_allowance_mismatch_before_any_read(self):
        for phase,flag in (('before',True),('after',False)):
            b=SimpleNamespace(finalization_only=flag)
            with self.subTest(phase=phase),patch.object(r,'read_launch') as read, self.assertRaises(ValueError):
                r.audit_worker('probe',phase,b)
            read.assert_not_called()

    def test_build_preparation_checks_qualification_before_full_scan_or_publication(self):
        auth=authorization()
        with patch.object(r.time,'monotonic',return_value=101),patch.object(r.os.path,'lexists',return_value=False),\
             patch.object(r,'read',return_value=(auth,ep('RESOURCE_AUTHORIZATION.json.gz'))),\
             patch.object(r,'validated_tests'),patch.object(r,'qualified_gc',side_effect=ValueError('unqualified')),\
             patch.object(r,'full_resources') as scan,patch.object(r,'publish') as publish,self.assertRaises(ValueError):
            r.prepare(operation='build',owner_started=100)
        scan.assert_not_called();publish.assert_not_called()

    def test_preparation_requires_probe_role_cleanup_before_any_reuse(self):
        for path in (r.PATHS['export'],r.PATHS['build'],r.PATHS['candidate']):
            with self.subTest(path=path),patch.object(r.time,'monotonic',return_value=101),\
                 patch.object(r.os.path,'lexists',side_effect=lambda p:p==path),patch.object(r,'read') as read,\
                 self.assertRaises(ValueError):r.prepare(operation='build',owner_started=100)
            read.assert_not_called()


class PublicationReserveTests(unittest.TestCase):
    def test_normal_resource_write_cannot_consume_terminal_reserve(self):
        value=dict(status='TEST');wire=r.previous.raw_json(value)
        with patch.object(r.previous,'safe',side_effect=lambda p:Path(p)),\
             patch.object(r.os.path,'lexists',return_value=False),\
             patch.object(r.previous,'bytes_in',return_value=r.NORMAL_CONTROL_LIMIT_BYTES-len(wire)),\
             patch.object(Path,'open') as opened,self.assertRaises(ValueError):
            r.publish(r.C/'RESERVE_TEST.json',value)
        opened.assert_not_called()
        self.assertEqual(r.NORMAL_CONTROL_LIMIT_BYTES+r.FINAL_RECEIPT_RESERVE_BYTES,3*r.MIB)

    def test_normal_publication_below_boundary_keeps_full_receipt_slot(self):
        value=dict(status='TEST');wire=r.previous.raw_json(value);stream=MagicMock();stream.fileno.return_value=77
        expected=ep('RESERVE_TEST.json')
        with patch.object(r.previous,'safe',side_effect=lambda p:Path(p)),\
             patch.object(r.os.path,'lexists',return_value=False),\
             patch.object(r.previous,'bytes_in',return_value=r.NORMAL_CONTROL_LIMIT_BYTES-len(wire)-1),\
             patch.object(Path,'open') as opened,patch.object(r.os,'fsync'),patch.object(r,'pin',return_value=expected):
            opened.return_value.__enter__.return_value=stream
            self.assertEqual(r.publish(r.C/'RESERVE_TEST.json',value),expected)
        stream.write.assert_called_once_with(wire)


if __name__ == '__main__':
    unittest.main()
