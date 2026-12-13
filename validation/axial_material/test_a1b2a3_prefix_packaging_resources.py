"""Pure continuation ledger/protocol checks; no compiler, copy or transport."""
from __future__ import annotations
import copy
from contextlib import ExitStack
import io
import json
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest
from unittest.mock import MagicMock,patch

import a1b2a3_prefix_packaging_resources as r


def ep(name,parent=None):
    return dict(path=str((r.C if parent is None else parent)/name),size_bytes=1,sha256='a'*64)


def budget(worker=False,after=False):
    return dict(elapsed_seconds=5.,peak_rss_bytes=20*r.MIB,threads=1,wall_cap_seconds=300,
        work_cap_seconds=290,rss_cap_bytes=512*r.MIB,worker_elapsed_seconds=3.,
        worker_cap_seconds=20 if worker else None,finalization_only=after)


def fixture(phase='before'):
    sources={f'/fixture/source{i:03}.py':dict(path=f'/fixture/source{i:03}.py',size_bytes=i,sha256='b'*64) for i in range(111)}
    base=dict(root_paths=[f'/fixture/root{i:03}' for i in range(162)],
        implementation_source_inventory_complete=True,new_source_pins=sources,pending_expected_source_paths=[],
        values=dict(projected_fresh_bytes=3500*r.MIB,projected_source_bytes=16*r.MIB,
            projected_history_bytes=40*2**30,projected_free_after_reserves_bytes=100*2**30))
    controls={p:(i+1)*100 for i,p in enumerate(r.CONTROLS)}
    value=dict(schema=r.RESOURCE_SCHEMA,status='MEASURED_NOT_ADMITTED',operation='build',phase=phase,
        owner_started=100.,**r.common_fields(),source_pins=sources,inherited_resource_audit=base,
        root_paths=r.complete_roots(base),inherited_root_paths=r.inherited_roots(base),control_actual_bytes=controls,
        role_usage=r.zero_usage(),retired_path_observations={k:dict(path=p,state='ABSENT') for k,p in r.OLD_PATHS.items()},
        forecast=r.project_budget(base,controls),native_children_started=0,read_only=True,budget=budget(after=phase=='after'))
    return copy.deepcopy(value)


def auth():
    return dict(schema=r.AUTHORIZATION_SCHEMA,status='APPROVED_PREPARATION_ONLY',
        **copy.deepcopy(r.common_fields()),allowed_operations=list(r.ALLOWED_OPERATIONS),
        user_statement='Same user, original 4.25GiB/96MiB and time/memory limits, cold build after fix, no transport.')


def preparation():
    resources=fixture('prepare');resources['status']='PASS_PREPARATION_RESOURCES';sources=resources['source_pins']
    tools={k:dict(path='/tools/'+k,size_bytes=1,sha256='c'*64) for k in
        ('fc','cc','cpp','make','ar','otool','install_name_tool','codesign','xcrun','ps','python')}
    aliases={k:v['path'] for k,v in tools.items()}
    tests=dict(schema=r.TEST_SCHEMA,status='PASS',tests=800,failures=0,errors=0,skipped=0,
        modules=list(r.TEST_MODULES),source_pins=sources,budget=budget(),compiler_started=False,transport_started=False)
    trp,ttp,ap,rp=(ep(n) for n in ('TESTS.json.gz','TESTS_TOOL_RETURN.json','RESOURCE_AUTHORIZATION.json.gz','RESOURCES_BUILD.json.gz'))
    tool=dict(calls=[dict(exit_code=0,output=json.dumps(dict(status='PASS',report_pin=trp)))])
    regression=dict(report_pin=trp,tool_return_pin=ttp,tests=800)
    gc=ep('GC_QUALIFICATION.json.gz',r.CONTROL_ROOT);cp=ep('COPY_QUALIFICATION.json.gz')
    resources.update(authorization_checked=True,authorization_pin=ap,regression=regression,
        tool_pins=tools,tool_aliases=aliases,gc_qualification_pin=gc,copy_qualification_pin=cp)
    receipt=dict(schema=r.PREPARATION_SCHEMA,status='PASS_PREPARATION_ONLY',operation='build',
        **copy.deepcopy(r.common_fields()),source_manifest_sha256='d'*64,source_pins=sources,
        tool_pins=tools,tool_aliases=aliases,resource_report_pin=rp,authorization_pin=ap,regression=regression,
        owner_started=100.,measured=resources['forecast'],gc_qualification_pin=gc,copy_qualification_pin=cp)
    copyq=dict(status='COPY_FIXTURE',**{k:receipt[k] for k in ('gc_qualification_pin','source_pins','tool_pins',
        'tool_aliases','source_manifest_sha256','paths','limits','resource_caps')})
    docs={ap['path']:(auth(),ap),rp['path']:(resources,rp),trp['path']:(tests,trp),ttp['path']:(tool,ttp),
          cp['path']:(copyq,cp),gc['path']:({'fixture':'frozen-gc-103'},gc)}
    return copy.deepcopy(receipt),copy.deepcopy(docs)


def evidence(docs):
    stack=ExitStack()
    stack.enter_context(patch.object(r,'read',side_effect=lambda p,c:docs[str(p)]))
    stack.enter_context(patch.object(r,'verify'))
    stack.enter_context(patch.object(r,'assert_retired_paths_absent'))
    stack.enter_context(patch.object(r,'validate_gc_reuse'))
    stack.enter_context(patch.object(r,'validate_copy_qualification'))
    return stack


def audit(phase='before'):
    return dict(schema=r.AUDIT_SCHEMA,status='PASS_READONLY_RESOURCE_AUDIT',operation='build',phase=phase,
        owner_started=100.,owner_pid=123,launch_pin=ep('BUILD_LAUNCH.json.gz'),resources=fixture(phase),
        budget=budget(True,phase=='after'),transport_started=False,initialization_started=False,execution_admitted=False)


class LedgerTests(unittest.TestCase):
    def test_all_177_roots_remain_and_only_three_new_roots_are_added(self):
        a=fixture();self.assertEqual(len(a['root_paths']),180)
        self.assertEqual(a['root_paths'][:177],a['inherited_root_paths'])
        self.assertEqual(set(a['root_paths'][177:]),{r.PATHS[k] for k in r.ROLES})
        self.assertEqual(a['root_paths'].count(str(r.CONTROL_ROOT)),1)
        self.assertNotIn(str(r.C),a['root_paths'])

    def test_parent_control_has_exactly_one_full_reserve(self):
        a=fixture();f=a['forecast'];b=a['inherited_resource_audit']['values']
        for key,delta in (('projected_fresh_bytes',735*r.MIB),('projected_source_bytes',317*r.MIB//4),
                          ('projected_history_bytes',1503*r.MIB)):
            self.assertEqual(f[key]-b[key],delta)
        self.assertEqual(f['complete_six_control_reserve_bytes'],15*r.MIB)
        self.assertEqual(f['complete_directory_reserve_bytes'],640*r.MIB)
        self.assertEqual(f['additional_source_disk_reserve_bytes'],80*r.MIB)
        self.assertEqual(f['additional_fresh_cap_history_free_reserve_bytes'],768*r.MIB)
        self.assertTrue(f['original_unconditional_reserves_retained'])
        self.assertTrue(f['old_future_outputs_not_reused'])

    def test_control_root_is_parent_while_receipts_use_packaging_namespace(self):
        self.assertEqual(r.C,r.CONTROL_ROOT/'packaging')
        self.assertEqual(r.PATHS['control'],str(r.CONTROL_ROOT))
        self.assertEqual(r.CONTROL_ENVELOPES[str(r.CONTROL_ROOT)],5*r.MIB)
        self.assertEqual({v for p,v in r.CONTROL_ENVELOPES.items() if p!=str(r.CONTROL_ROOT)},{2*r.MIB})
        self.assertEqual(r.SOURCE_ENVELOPES['control'],5*r.MIB)

    def test_evidence_redistribution_keeps_source_reserve_and_total_caps(self):
        self.assertEqual(r.SOURCE_ENVELOPES,dict(export=121*r.MIB//4,build=32*r.MIB,candidate=2*r.MIB,control=5*r.MIB))
        self.assertEqual(sum(r.SOURCE_ENVELOPES.values()),277*r.MIB//4)
        a=fixture();f=a['forecast'];b=a['inherited_resource_audit']['values']
        self.assertEqual(f['projected_source_bytes'],b['projected_source_bytes']+53*r.MIB//4+66*r.MIB)
        old_fresh=b['projected_fresh_bytes']+53*r.MIB//4+640*r.MIB+80*r.MIB
        self.assertEqual(f['projected_fresh_bytes']-old_fresh,7*r.MIB//4)
        self.assertEqual(r.CAPS,dict(fresh_bytes=17*2**28,source_bytes=96*r.MIB))

    def test_complete_previous_export_fits_reallocated_source_envelope(self):
        usage=r.zero_usage();usage['export']=dict(bytes=15193627,source_bytes=15193627,files=1479)
        self.assertEqual(r.validate_usage(usage),usage)
        self.assertEqual(r.SOURCE_ENVELOPES['export']-usage['export']['source_bytes'],16525797)
        usage['export']=dict(bytes=121*r.MIB//4+1,source_bytes=121*r.MIB//4+1,files=1479)
        with self.assertRaises(ValueError):r.validate_usage(usage)

    def test_old_nine_role_paths_must_all_be_absent(self):
        self.assertEqual(set(r.OLD_PATHS),{f'{n}.{k}' for n in ('07','08','09') for k in r.ROLES})
        for path in r.OLD_PATHS.values():
            with self.subTest(path=path),patch.object(r.previous,'safe',side_effect=Path),\
                 patch.object(r.os.path,'lexists',side_effect=lambda p:p==path),self.assertRaises(ValueError):r.assert_retired_paths_absent()

    def test_control_missing_overflow_negative_bool_and_other_root_refused(self):
        a=fixture()
        for path in r.CONTROLS:
            for value in (r.CONTROL_ENVELOPES[path],-1,True,None):
                amounts=dict(a['control_actual_bytes'])
                if value is None:del amounts[path]
                else:amounts[path]=value
                with self.subTest(path=path,value=value),self.assertRaises(ValueError):r.project_budget(a['inherited_resource_audit'],amounts)
        amounts=dict(a['control_actual_bytes']);amounts[str(r.C)]=0
        with self.assertRaises(ValueError):r.project_budget(a['inherited_resource_audit'],amounts)

    def test_parent_growth_consumes_reserve_without_new_fresh_or_source_charge(self):
        a=fixture();amounts=dict(a['control_actual_bytes']);amounts[str(r.CONTROL_ROOT)]+=10000
        f=r.project_budget(a['inherited_resource_audit'],amounts)
        self.assertEqual(f['projected_fresh_bytes'],a['forecast']['projected_fresh_bytes'])
        self.assertEqual(f['projected_source_bytes'],a['forecast']['projected_source_bytes'])
        self.assertEqual(f['projected_free_after_reserves_bytes']-a['forecast']['projected_free_after_reserves_bytes'],10000)
        self.assertEqual(f['control_actual_bytes']+f['control_remaining_bytes'],15*r.MIB)

    def test_nested_roots_or_old_root_omission_cannot_reduce_ledger(self):
        for mode in ('ancestor','missing','duplicate','incomplete'):
            a=fixture();base=a['inherited_resource_audit']
            if mode=='ancestor':base['root_paths'][0]=str(r.ART)
            elif mode=='missing':base['root_paths'].pop()
            elif mode=='duplicate':base['root_paths'][-1]=base['root_paths'][0]
            else:base['implementation_source_inventory_complete']=False
            with self.subTest(mode=mode),self.assertRaises(ValueError):r.project_budget(base,a['control_actual_bytes'])

    def test_original_caps_and_all_integer_budget_fields_are_strict(self):
        a=fixture()
        for caps in ({**r.CAPS,'source_bytes':100*r.MIB},{**r.CAPS,'fresh_bytes':True}):
            with self.assertRaises(ValueError):r.project_budget(a['inherited_resource_audit'],a['control_actual_bytes'],caps=caps)
        for key in a['inherited_resource_audit']['values']:
            base=copy.deepcopy(a['inherited_resource_audit']);base['values'][key]=float('nan')
            with self.subTest(key=key),self.assertRaises(ValueError):r.project_budget(base,a['control_actual_bytes'])

    def test_role_physical_envelopes_unchanged_and_build_source_still_bounded(self):
        a=fixture();u=r.zero_usage();u['build']=dict(bytes=32*r.MIB+1,source_bytes=32*r.MIB+1,files=1)
        with self.assertRaises(ValueError):r.project_budget(a['inherited_resource_audit'],a['control_actual_bytes'],role_usage=u)
        self.assertEqual(r.ROLE_BYTES,dict(export=32*r.MIB,build=512*r.MIB,candidate=96*r.MIB))


class EvidenceTests(unittest.TestCase):
    def test_current_sources_preserve_exact_frozen103_and_add_exact8(self):
        old={f'/fixture/old{i}.py':dict(path=f'/fixture/old{i}.py',sha256='a'*64) for i in range(103)}
        report=dict(status='PASS_PREPARATION_RESOURCES',source_pins=old)
        with patch.object(r,'read',return_value=(report,dict(sha256=r.OLD_REPORT_SHA))),\
             patch.object(r.inherited,'current_sources',return_value=(old,{})),patch.object(r,'pin',side_effect=lambda p,c:dict(path=str(p))):
            got,_=r.current_sources()
        self.assertEqual(len(got),111);self.assertEqual({p:got[p] for p in old},old)
        self.assertEqual(set(got)-set(old),{str(r.ROOT/n) for n in r.NEW_SOURCE_NAMES})

    def test_wrong_anchor_or_changed_frozen_source_refused(self):
        with patch.object(r,'read',return_value=({'status':'PASS_PREPARATION_RESOURCES'},dict(sha256='0'*64))),self.assertRaises(ValueError):r.current_sources()
        old={f'/fixture/old{i}.py':dict(path=f'/fixture/old{i}.py') for i in range(103)}
        changed=copy.deepcopy(old);changed[next(iter(changed))]['size_bytes']=1
        with patch.object(r,'read',return_value=(dict(status='PASS_PREPARATION_RESOURCES',source_pins=old),dict(sha256=r.OLD_REPORT_SHA))),\
             patch.object(r.inherited,'current_sources',return_value=(changed,{})),self.assertRaises(ValueError):r.current_sources()

    def test_same_user_exact_authorization_and_operations(self):
        a=auth();self.assertIs(r.validate_authorization(a),a)
        for change in (lambda x:x.update(scope=str(r.CONTROL_ROOT)),lambda x:x.update(extra=True),
                       lambda x:x.update(allowed_operations=['build']),lambda x:x['user_identity'].update(uid=True),
                       lambda x:x['limits'].update(threads=True),lambda x:x.update(transport_authorized=0)):
            a=auth();change(a)
            with self.subTest(change=change),self.assertRaises(ValueError):r.validate_authorization(a)
        with patch.object(r.os,'geteuid',return_value=r.os.getuid()+1),self.assertRaises(ValueError):r.validate_authorization(auth())

    def test_resource_forecast_is_recomputed_and_no_qualification_is_needed(self):
        a=fixture()
        with patch.object(r,'qualified_gc',side_effect=AssertionError('raw budget cannot require GC')),\
             patch.object(r,'qualified_copy',side_effect=AssertionError('raw budget cannot require copy')):
            self.assertIs(r.validate_resources(a,operation='build',phase='before',owner_started=100,source_pins=a['source_pins']),a)
        a['forecast']['projected_source_bytes']-=1
        with self.assertRaises(ValueError):r.validate_resources(a,operation='build',phase='before',owner_started=100,source_pins=a['source_pins'])

    def test_raw_full_budget_can_be_measured_before_any_copy_qualification(self):
        a=fixture('prepare');base=a['inherited_resource_audit']
        with patch.object(r.time,'monotonic',return_value=101),\
             patch.object(r,'current_sources',return_value=(a['source_pins'],{})),\
             patch.object(r,'assert_retired_paths_absent',return_value=a['retired_path_observations']),\
             patch.object(r.accounting,'collect_evidence',return_value=base),\
             patch.object(r.previous,'bytes_in',side_effect=lambda p:a['control_actual_bytes'][str(p)]),\
             patch.object(r,'scan_roles',return_value=r.zero_usage()),\
             patch.object(r,'read',return_value=({'root_paths':r.inherited_roots(base)},{})),\
             patch.object(r,'verify'),patch.object(r.resource,'getrusage',return_value=SimpleNamespace(ru_maxrss=20*r.MIB)),\
             patch.object(r,'qualified_gc',side_effect=AssertionError('raw GC dependency')),\
             patch.object(r,'qualified_copy',side_effect=AssertionError('raw copy dependency')):
            result=r.full_resources(operation='build',phase='prepare',owner_started=100)
        self.assertEqual(result['status'],'MEASURED_NOT_ADMITTED')
        self.assertEqual(len(result['root_paths']),180)
        self.assertIs(r.validate_resources(result,operation='build',phase='prepare',owner_started=100,source_pins=a['source_pins']),result)

    def test_source_count_scope_retired_observation_and_process_flags_are_strict(self):
        for change in (lambda a:a.update(read_only=False),lambda a:a.update(native_children_started=False),
                       lambda a:a.update(scope=str(r.CONTROL_ROOT)),lambda a:a.update(operation='probe'),
                       lambda a:a['source_pins'].pop(next(iter(a['source_pins']))),
                       lambda a:a['retired_path_observations']['09.build'].update(state='PRESENT')):
            a=fixture();sources=copy.deepcopy(a['source_pins']);change(a)
            with self.subTest(change=change),self.assertRaises(ValueError):r.validate_resources(a,operation='build',phase='before',owner_started=100,source_pins=sources)

    def test_complete_receipt_has_both_qualifications(self):
        receipt,_=preparation();self.assertIs(r.validate_preparation_shape(receipt),receipt)
        for key in ('gc_qualification_pin','copy_qualification_pin'):
            changed=copy.deepcopy(receipt);changed.pop(key)
            with self.subTest(key=key),self.assertRaises(ValueError):r.validate_preparation_shape(changed)

    def test_light_receipt_uses_once_only_copy_authority_that_already_replays_gc(self):
        receipt,docs=preparation()
        with evidence(docs),patch.object(r,'validate_gc_reuse') as gc,patch.object(r,'validate_copy_qualification') as cp:
            self.assertIs(r.validate_preparation_evidence(receipt),receipt)
        gc.assert_not_called();cp.assert_called_once()

    def test_historical_prepare_clock_does_not_expire_later_build(self):
        receipt,docs=preparation()
        with evidence(docs),patch.object(r.time,'monotonic',return_value=100000):self.assertIs(r.validate_preparation_evidence(receipt),receipt)

    def test_copy_authoritys_gc_or_copy_failure_cannot_be_overridden_by_resource_pass(self):
        for reason in ('old GC proof rejected','actual copy proof rejected'):
            receipt,docs=preparation()
            with self.subTest(reason=reason),evidence(docs),patch.object(r,'validate_copy_qualification',side_effect=ValueError(reason)),self.assertRaises(ValueError):r.validate_preparation_evidence(receipt)

    def test_original_gc_pin_path_cannot_be_relocated_under_packaging(self):
        receipt,docs=preparation();receipt['gc_qualification_pin']['path']=str(r.C/'GC_QUALIFICATION.json.gz')
        with evidence(docs),self.assertRaises(ValueError):r.validate_preparation_evidence(receipt)

    def test_copy_pin_source_closure_and_resource_binding_are_exact(self):
        for kind in ('pin','source','resource'):
            receipt,docs=preparation()
            if kind=='pin':receipt['copy_qualification_pin']['sha256']='f'*64
            elif kind=='source':docs[str(r.C/'COPY_QUALIFICATION.json.gz')][0]['source_pins'].pop(next(iter(receipt['source_pins'])))
            else:docs[str(r.C/'RESOURCES_BUILD.json.gz')][0]['copy_qualification_pin']['sha256']='f'*64
            with self.subTest(kind=kind),evidence(docs),self.assertRaises(ValueError):r.validate_preparation_evidence(receipt)

    def test_all_old_and_new_regression_modules_remain_mandatory(self):
        self.assertEqual(len(r.TEST_MODULES),18);self.assertEqual(r.TEST_MODULES[4:],r.inherited.TEST_MODULES)
        receipt,docs=preparation();tests,rp=docs[str(r.C/'TESTS.json.gz')];tool,_=docs[str(r.C/'TESTS_TOOL_RETURN.json')]
        for module in r.TEST_MODULES:
            changed=copy.deepcopy(tests);changed['modules'].remove(module)
            with self.subTest(module=module),self.assertRaises(ValueError):r.validate_test_evidence(changed,tool,rp,receipt['source_pins'])

    def test_unclosed_actual_tests_or_skips_refused(self):
        receipt,docs=preparation();tests,rp=docs[str(r.C/'TESTS.json.gz')];tool,_=docs[str(r.C/'TESTS_TOOL_RETURN.json')]
        bad=copy.deepcopy(tool);bad['calls'][-1]['session_id']=1
        with self.assertRaises(ValueError):r.validate_test_evidence(tests,bad,rp,receipt['source_pins'])
        tests['skipped']=1
        with self.assertRaises(ValueError):r.validate_test_evidence(tests,tool,rp,receipt['source_pins'])

    def test_authority_delegation_uses_v5_without_mutating_old_module(self):
        binding=SimpleNamespace(validate_gc_reuse=MagicMock(return_value='gc'),validate_copy_qualification=MagicMock(return_value='copy'))
        with patch.dict(sys.modules,{'a1b2a3_prefix_control_binding_v5':binding}):
            self.assertEqual(r.validate_gc_reuse({'fixture':1}),'gc')
            self.assertEqual(r.validate_copy_qualification({'fixture':2}),'copy')
        self.assertEqual(r.inherited.C,r.CONTROL_ROOT)
        self.assertEqual(r.inherited.PATHS['build'],'/private/tmp/a1b2a3-prefix-build-20261029-09')

    def test_formal_prepare_requires_copy_authority_before_publishing(self):
        with patch.object(r.time,'monotonic',return_value=101),\
                 patch.object(r.os.path,'lexists',return_value=False),patch.object(r,'read',return_value=(auth(),ep('RESOURCE_AUTHORIZATION.json.gz'))),\
                 patch.object(r,'validated_tests'),patch.object(r,'qualified_copy',side_effect=ValueError('qualification missing')),patch.object(r,'publish') as publish,\
                 self.assertRaises(ValueError):r.prepare(operation='build',owner_started=100)
        publish.assert_not_called()

    def test_every_copy_qualified_fact_is_bound_to_preparation(self):
        for field in ('gc_qualification_pin','source_pins','tool_pins','tool_aliases','source_manifest_sha256','paths','limits','resource_caps'):
            receipt,docs=preparation();docs[str(r.C/'COPY_QUALIFICATION.json.gz')][0][field]=None
            with self.subTest(field=field),evidence(docs),self.assertRaises(ValueError):r.validate_preparation_evidence(receipt)

    def test_formal_prepare_cannot_relocate_gc_even_inside_copy_qualification(self):
        q=dict(gc_qualification_pin=ep('GC_QUALIFICATION.json.gz'))
        with patch.object(r.time,'monotonic',return_value=101),patch.object(r.os.path,'lexists',return_value=False),\
             patch.object(r,'read',return_value=(auth(),ep('RESOURCE_AUTHORIZATION.json.gz'))),patch.object(r,'validated_tests'),\
             patch.object(r,'qualified_copy',return_value=(q,ep('COPY_QUALIFICATION.json.gz'))),\
             patch.object(r,'publish') as publish,self.assertRaises(ValueError):r.prepare(operation='build',owner_started=100)
        publish.assert_not_called()


class ClockAndLaunchTests(unittest.TestCase):
    def launch(self):
        return dict(schema=r.LAUNCH_SCHEMAS['build'],operation='build',owner_started=300.,owner_pid=123,
            preparation_pin=ep('PREPARATION_BUILD.json.gz'),limits=copy.deepcopy(r.LIMITS),paths=copy.deepcopy(r.PATHS),transport_started=False)

    def test_actual_build_claim_has_new_schema_and_its_own_shared_clock(self):
        a=self.launch();self.assertIs(r.validate_launch(a,operation='build',owner_started=300,owner_pid=123),a)
        for change in (lambda x:x.update(owner_started=100),lambda x:x.update(owner_pid=True),
                       lambda x:x.update(schema=r.inherited.LAUNCH_SCHEMAS['build']),
                       lambda x:x['preparation_pin'].update(path=str(r.CONTROL_ROOT/'PREPARATION_BUILD.json.gz'))):
            a=self.launch();change(a)
            with self.subTest(change=change),self.assertRaises(ValueError):r.validate_launch(a,operation='build',owner_started=300,owner_pid=123)

    def test_probe_operation_is_rejected_everywhere(self):
        with self.assertRaises(ValueError):r.operation_path('PREPARATION','probe')
        with self.assertRaises(ValueError):r.audit_report_path('probe','before')
        with self.assertRaises(ValueError):r.validate_launch(self.launch(),operation='probe',owner_started=300)

    def test_only_readonly_after_audit_can_use_final_ten_seconds(self):
        a=audit('after')
        for value in (a['budget'],a['resources']['budget']):value['elapsed_seconds']=299.5
        self.assertIs(r.validate_audit_report(a,'after',100,a['resources']['source_pins']),a['resources'])
        for phase in ('prepare','before'):
            value=fixture(phase);value['budget'].update(elapsed_seconds=299.5,finalization_only=True)
            with self.subTest(phase=phase),self.assertRaises(ValueError):r.validate_resources(value,operation='build',phase=phase,owner_started=100,source_pins=value['source_pins'])

    def test_after_300_or_worker20_and_rss512_still_refuse(self):
        for key,value in (('elapsed_seconds',300),('worker_elapsed_seconds',20),('peak_rss_bytes',512*r.MIB),('threads',True)):
            a=audit('after');a['budget'][key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):r.validate_audit_report(a,'after',100,a['resources']['source_pins'])

    def test_original_owner_clock_never_resets(self):
        with patch.object(r.time,'monotonic',return_value=389.9):self.assertEqual(r.owner_clock(100),100)
        with patch.object(r.time,'monotonic',return_value=390),self.assertRaises(ValueError):r.owner_clock(100)
        with patch.object(r.time,'monotonic',return_value=399.9):self.assertEqual(r.owner_clock(100,finalization_only=True),100)
        with patch.object(r.time,'monotonic',return_value=400),self.assertRaises(ValueError):r.owner_clock(100,finalization_only=True)

    def test_audit_actual_parent_and_claim_pin_are_not_optional(self):
        prep,_=preparation()
        with patch.object(r,'read',side_effect=[(self.launch(),ep('BUILD_LAUNCH.json.gz')),(prep,ep('PREPARATION_BUILD.json.gz'))]),\
             patch.object(r.os,'getppid',return_value=124),patch.object(r,'validate_preparation_evidence'),self.assertRaises(ValueError):
            r.read_launch(lambda:None,operation='build',owner_started=300)


class ParentControlTests(unittest.TestCase):
    def test_writes_measure_whole_parent_including_historical_evidence(self):
        value=dict(status='TEST');wire=r.previous.raw_json(value)
        with patch.object(r.previous,'safe',side_effect=Path),patch.object(r.os.path,'lexists',return_value=False),\
             patch.object(r.previous,'bytes_in',return_value=r.NORMAL_CONTROL_LIMIT_BYTES-len(wire)) as size,\
             patch.object(Path,'open') as opened,self.assertRaises(ValueError):r.publish(r.C/'TEST.json',value)
        size.assert_called_once_with(r.CONTROL_ROOT);opened.assert_not_called()
        self.assertEqual(r.NORMAL_CONTROL_LIMIT_BYTES+r.FINAL_RECEIPT_RESERVE_BYTES,5*r.MIB)

    def test_new_receipt_must_not_overwrite_parent_or_old_subdirectory(self):
        for path in (r.CONTROL_ROOT/'TEST.json',r.C/'nested'/'TEST.json'):
            with self.subTest(path=path),patch.object(r.previous,'safe',side_effect=Path),\
                 patch.object(r.os.path,'lexists',return_value=False),self.assertRaises(ValueError):r.publish(path,{})

    def test_audit_stdout_live_boundary_counts_entire_parent_control(self):
        resources=fixture();prep,_=preparation()
        resources['inherited_resource_audit'].update(filesystem_free_bytes=12345,baseline_open_unlinked_bytes=0)
        b=SimpleNamespace(started=100,finalization_only=False,check=MagicMock(),facts=lambda:budget(True))
        output=io.StringIO()
        with patch.object(r.sys,'addaudithook'),patch.object(r,'read_launch',return_value=({'owner_pid':123},ep('BUILD_LAUNCH.json.gz'),prep)),\
             patch.object(r,'full_resources',return_value=resources),patch.object(r,'publish',return_value=ep('RESOURCE_AUDIT_BUILD_BEFORE.json.gz')),\
             patch('sys.stdout',output):self.assertEqual(r.audit_worker('build','before',b),0)
        summary=json.loads(output.getvalue())
        self.assertEqual(summary['active_owned_bytes'],resources['control_actual_bytes'][str(r.CONTROL_ROOT)])
        self.assertEqual(summary['report_pin']['path'],str(r.C/'RESOURCE_AUDIT_BUILD_BEFORE.json.gz'))
        self.assertEqual(summary['filesystem_free_bytes'],12345)

    def test_childless_audit_hook_forbids_native_and_signals(self):
        for event in ('subprocess.Popen','os.system','os.fork','os.posix_spawn','os.exec','os.kill','os.killpg'):
            with self.subTest(event=event),self.assertRaises(ValueError):r.no_process(event,())

    def test_unknown_build_binary_is_source_and_macho_object_only_exempts_subset(self):
        from test_a1b2a3_prefix_gc_resources import FakeFile,FakeRoot
        for name,expected_source in (('unknown.bin',8),('object.o',0)):
            file=FakeFile(name)
            with self.subTest(name=name),patch.object(r.previous,'safe',side_effect=lambda p:FakeRoot([file]) if p==r.PATHS['build'] else FakeRoot()),\
                 patch.object(r.previous,'binary_content',return_value=True):row=r.scan_roles()['build']
            self.assertEqual(row,dict(bytes=8,source_bytes=expected_source,files=1))


if __name__=='__main__':unittest.main()
