"""Pure resource/identity/clock boundary checks; no collector or child process."""
import copy
import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import types
import unittest
from unittest.mock import patch
import a1b2a3_prefix_forward_preparation_v2 as m


def fake_pin(path,size=7):
    return dict(path=str(path),size_bytes=size,sha256='a'*64,identity=[1,2,3,1,size,4,5])

def sources():
    old={str(m.ROOT/('fixture_old_'+str(i)+'.py')):fake_pin(m.ROOT/('fixture_old_'+str(i)+'.py')) for i in range(161)}
    result={**old,**{str(m.ROOT/n):fake_pin(m.ROOT/n) for n in m.NEW_SOURCE_NAMES}}
    return old,result

def base():
    return dict(schema='SPOT_PREFIX_FORWARD_RETAINED_SCOPE_V2',
        all_existing_reserves_retained=True,source_payload_added_once=True,
        old_build_slots_reused=False,old_output_reserves_reused=False,
        execution_admitted=False,transport_authorized=False,
        root_paths=['/private/tmp/retained-fixture-'+str(i) for i in range(186)],
        source_pins={'/fixture':{'path':'/fixture'}},gates=dict(fresh=False,source=False,history=True,free=True),
        values=dict(projected_fresh_bytes=4*2**30,projected_source_bytes=101*m.MIB,
            projected_history_bytes=30*2**30,projected_free_after_reserves_bytes=80*2**30,
            future_output_bytes=32*m.MIB,admission_control_current_bytes=m.MIB,
            old_output_reserves_reused=False,gates=dict(fresh=True,source=True,history=True,free=True,old_output=True,old_control=True)))


class BudgetTests(unittest.TestCase):
    def test_original_clock_before_and_finalization(self):
        with patch.object(m.time,'monotonic',return_value=291):
            with self.assertRaises(Exception):m.owner_clock(0)
            self.assertEqual(m.owner_clock(0,finalization_only=True),0)
        with patch.object(m.time,'monotonic',return_value=300):
            with self.assertRaises(Exception):m.owner_clock(0,finalization_only=True)
    def test_invalid_clock_values(self):
        for value in (-1,float('nan'),True,float('inf')):
            with self.subTest(value=value),self.assertRaises(Exception):m.owner_clock(value)
    def test_finalization_only_audit_worker(self):
        with self.assertRaises(Exception):m.Budget(m.time.monotonic(),finalization_only=True)
    def test_child_twenty_seconds_not_reset(self):
        with patch.object(m.time,'monotonic',return_value=100),patch.object(m,'STARTED',90):
            b=m.Budget(0,worker=True)
        with patch.object(m.time,'monotonic',return_value=110):
            with self.assertRaises(Exception):b.check()
    def test_memory_and_single_thread_boundaries(self):
        with patch.object(m.time,'monotonic',return_value=10):
            b=m.Budget(0)
            with patch.object(m.resource,'getrusage',return_value=types.SimpleNamespace(ru_maxrss=512*m.MIB)):
                with self.assertRaises(Exception):b.check()
            with patch.object(m.resource,'getrusage',return_value=types.SimpleNamespace(ru_maxrss=0)),patch.object(m.threading,'active_count',return_value=2):
                with self.assertRaises(Exception):b.check()


class AccountingTests(unittest.TestCase):
    def test_frozen_real_inherited_fields_survive_projection(self):
        saved,p=m.read(m.DRAFT)
        self.assertEqual(p['sha256'],m.DRAFT_SHA)
        b=base();b['values']=copy.deepcopy(saved['current_measured_values'])
        original=copy.deepcopy(b['values'])
        value=m.project_budget(b,m.zero_usage(),0)
        for key,amount in zip(m.proposal.FIELDS,[718,72,1486,-1486]):
            self.assertEqual(value[key]-original[key],amount*m.MIB)
        self.assertEqual(b['values'],original)
        self.assertIs(value['all_existing_reserves_retained'],True)
        self.assertIs(value['old_build_slots_reused'],False)
        self.assertEqual(value['root_count'],190)
        b['values']['old_output_reserves_reused']=True
        with self.assertRaises(Exception):m.project_budget(b,m.zero_usage(),0)

    def test_complete_190_roots_and_old_caps_comparison_only(self):
        b=base();before=copy.deepcopy(b);v=m.project_budget(b,m.zero_usage(),0)
        self.assertEqual(b,before)
        self.assertEqual(len(m.complete_roots(b['root_paths'])),190)
        self.assertTrue(all(v['gates'].values()))
        self.assertTrue(v['old_reference_gates']['source'])
        self.assertTrue(v['old_caps_comparison_only'])
        self.assertTrue(v['all_existing_reserves_retained'])
    def test_full_formula_all_four_directions(self):
        b=base();v=m.project_budget(b,m.zero_usage(),0)
        delta=[718,72,1486,-1486]
        for key,amount in zip(m.proposal.FIELDS,delta):
            self.assertEqual(v[key]-b['values'][key],amount*m.MIB)
        self.assertEqual(v['additional_source_disk_reserve_bytes'],72*m.MIB)
        self.assertEqual(v['additional_fresh_cap_history_free_reserve_bytes'],768*m.MIB)
    def test_manifest_actual_converts_reserve_once(self):
        b=base();size=12345;v0=m.project_budget(b,m.zero_usage(),0)
        for key in m.proposal.FIELDS[:3]:b['values'][key]+=size
        b['values'][m.proposal.FIELDS[3]]-=size
        v=m.project_budget(b,m.zero_usage(),size)
        for key in m.proposal.FIELDS:self.assertEqual(v[key],v0[key])
        self.assertEqual(v['implementation_actual_bytes']+v['implementation_remaining_bytes'],m.MIB)
    def test_role_actual_releases_only_free_remaining(self):
        b=base();u=m.zero_usage();v0=m.project_budget(b,u,0)
        u['build'].update(bytes=17*m.MIB,source_bytes=2*m.MIB,files=8)
        v=m.project_budget(b,u,0)
        for key in m.proposal.FIELDS[:3]:self.assertEqual(v[key],v0[key])
        self.assertEqual(v[m.proposal.FIELDS[3]]-v0[m.proposal.FIELDS[3]],17*m.MIB)
        self.assertEqual(v['directory_actual_bytes']+v['directory_remaining_bytes'],645*m.MIB)
    def test_preserve_old_output_and_control_limits(self):
        for key,value,gate in [('future_output_bytes',128*m.MIB,'old_output'),('admission_control_current_bytes',2*m.MIB,'old_control')]:
            b=base();b['values'][key]=value
            self.assertFalse(m.project_budget(b,m.zero_usage(),0)['gates'][gate])
    def test_role_physical_and_source_limits(self):
        for role in m.ROLES:
            for key,bound in [('bytes',m.PHYSICAL[role]),('source_bytes',m.SOURCE_ENVELOPES[role])]:
                u=m.zero_usage();u[role][key]=bound+1
                if key=='source_bytes':u[role]['bytes']=bound+1
                with self.subTest(role=role,key=key),self.assertRaises(Exception):m.validate_usage(u)
    def test_unknown_role_negative_or_boolean_refused(self):
        for mutation in ('unknown','negative','boolean'):
            u=m.zero_usage()
            if mutation=='unknown':u['other']=u['control']
            elif mutation=='negative':u['build']['bytes']=-1
            else:u['control']['files']=True
            with self.subTest(mutation=mutation),self.assertRaises(Exception):m.validate_usage(u)
    def test_implementation_reserve_strict_boundary(self):
        for size in (m.MIB,m.MIB+1,-1,True):
            with self.subTest(size=size),self.assertRaises(Exception):m.project_budget(base(),m.zero_usage(),size)
    def test_missing_or_overlapping_old_root_refused(self):
        for mutation in ('missing','duplicate','new'):
            b=base()
            if mutation=='missing':b['root_paths'].pop()
            elif mutation=='duplicate':b['root_paths'][1]=b['root_paths'][0]
            else:b['root_paths'][0]=m.PATHS['build']
            with self.subTest(mutation=mutation),self.assertRaises(Exception):m.project_budget(b,m.zero_usage(),0)


class IdentityTests(unittest.TestCase):
    def test_all_eleven_canonical_tools_preserved(self):
        aliases={role:'/fixture/tools/'+role for role in m.TOOL_ROLES}
        aliases['python']='/fixture/tools/python3.12'
        tools={role:fake_pin(aliases[role]) for role in m.TOOL_ROLES}
        saved=dict(tool_pins=tools,tool_aliases=aliases);gp=fake_pin(m.prior.C/'BUILD_GATE.json.gz')
        gp['sha256']=m.GATE_SHA
        with patch.object(m,'read',return_value=(saved,gp)),patch.object(m,'verify') as verify, \
             patch.object(Path,'resolve',lambda p,strict=False:p),patch.object(m.sys,'executable',aliases['python']):
            proof=m.tool_alias_rebinding(tools,aliases)
            self.assertEqual(verify.call_count,11)
            self.assertEqual(proof['changed_roles'],[])
            self.assertEqual(proof['unchanged_full_tool_pins'],tools)
            self.assertFalse(proof['historical_documents_modified'])
            m.validate_tool_alias_rebinding(proof,tools,aliases)
            for mutation in ('other_alias','binary_identity','old_interpreter','different_target','proof'):
                t=copy.deepcopy(tools);a=dict(aliases)
                if mutation=='other_alias':a['fc']+='_other'
                elif mutation=='binary_identity':t['fc']['identity'][1]+=1
                elif mutation=='different_target':t['python']['path']='/elsewhere/python3.12'
                with self.subTest(mutation=mutation),self.assertRaises(Exception):
                    if mutation=='old_interpreter':
                        with patch.object(m.sys,'executable','/fixture/tools/python3'):m.tool_alias_rebinding(t,a)
                    elif mutation=='proof':
                        changed=copy.deepcopy(proof);changed['changed_roles']=['python']
                        m.validate_tool_alias_rebinding(changed,t,a)
                    else:m.tool_alias_rebinding(t,a)

    def test_exact_161_plus_ten_source_closure(self):
        old,all_sources=sources()
        self.assertEqual(m.validate_source_closure(all_sources,old),70)
        for mutation in ('missing','extra','old_change'):
            value=copy.deepcopy(all_sources)
            if mutation=='missing':value.pop(str(m.ROOT/m.NEW_SOURCE_NAMES[0]))
            elif mutation=='extra':value['/other.py']=fake_pin('/other.py')
            else:value[next(iter(old))]['sha256']='b'*64
            with self.subTest(mutation=mutation),self.assertRaises(Exception):m.validate_source_closure(value,old)
    def test_frozen_subset_digest(self):
        old,all_sources=sources()
        with patch.object(m,'OLD_SOURCE_SHA',m.digest(old)):
            self.assertEqual(m.frozen_source_subset(all_sources),old)
            all_sources[next(iter(old))]['sha256']='b'*64
            with self.assertRaises(Exception):m.frozen_source_subset(all_sources)
    def test_undeclared_dynamic_import_is_rejected(self):
        module=types.SimpleNamespace(__file__=str(m.ROOT/'unknown_import.py'))
        with patch.dict(m.execution.sys.modules,{'temporary_unknown':module}):
            with self.assertRaises(Exception):m.execution.validate_dynamic_sources({})
    def test_authorization_exact_shape_no_transport(self):
        auth=dict(schema=m.AUTHORIZATION_SCHEMA,status='APPROVED_PREPARATION_ONLY',user_statement='This round 5.875 GiB/248 MiB',
                  allowed_operations=list(m.ALLOWED_OPERATIONS),**m.common_fields())
        m.validate_authorization(auth)
        for mutation in ('cap','scope','transport','blank','extra','host'):
            value=copy.deepcopy(auth)
            if mutation=='cap':value['resource_caps']['source_bytes']-=1
            elif mutation=='scope':value['allowed_operations']=['transport']
            elif mutation=='transport':value['transport_authorized']=True
            elif mutation=='blank':value['user_statement']=' '
            elif mutation=='extra':value['other']=1
            else:value['environment']['uname'][1]+='-changed'
            with self.subTest(mutation=mutation),self.assertRaises(Exception):m.validate_authorization(value)
    def test_launch_same_clock_host_source_and_parent(self):
        pp=fake_pin(m.operation_path('PREPARATION','build'))
        launch=dict(schema=m.LAUNCH_SCHEMA,operation='build',owner_started=12.,owner_pid=99,
                    preparation_pin=pp,limits=m.LIMITS,paths=m.PATHS,transport_started=False,
                    environment=m.environment(),source_closure_sha256='a'*64)
        m.validate_launch(launch,operation='build',owner_started=12,owner_pid=99,preparation_pin=pp)
        for key,val in [('owner_started',13),('owner_pid',100),('transport_started',True),('source_closure_sha256','short')]:
            value=copy.deepcopy(launch);value[key]=val
            with self.subTest(key=key),self.assertRaises(Exception):
                m.validate_launch(value,operation='build',owner_started=12,owner_pid=99,preparation_pin=pp)
    def test_launch_read_binds_exact_preparation_closure(self):
        pp=fake_pin(m.operation_path('PREPARATION','build'));lp=fake_pin(m.launch_path('build'))
        prep=dict(source_closure_sha256='a'*64,environment=m.environment())
        launch=dict(schema=m.LAUNCH_SCHEMA,operation='build',owner_started=1,owner_pid=os.getppid(),
            preparation_pin=pp,limits=m.LIMITS,paths=m.PATHS,transport_started=False,
            source_closure_sha256='b'*64,environment=m.environment())
        with patch.object(m,'read',side_effect=[(launch,lp),(prep,pp)]),patch.object(m,'validate_preparation_evidence'):
            with self.assertRaises(Exception):m.read_launch(lambda:None,operation='build',owner_started=1)
    def test_exact_982_frozen_cases_no_new_aliases(self):
        ids=['case'+str(i) for i in range(982)]
        transformed,aliases=m.historical_test_ids({'tests':{'declared':ids}})
        self.assertEqual(transformed,ids);self.assertEqual(aliases,{})
        for change in (ids[:-1],ids+["extra"],ids[:-1]+[ids[0]]):
            with self.assertRaises(Exception):m.historical_test_ids({'tests':{'declared':change}})

    def test_publication_is_exclusive_and_prechecked(self):
        with tempfile.TemporaryDirectory() as directory:
            c=Path(directory).resolve();p=c/'RECEIPT.json.gz'
            with patch.object(m,'C',c):
                actual=m.publish(p,{'ok':True})
                self.assertEqual(actual['path'],str(p))
                with self.assertRaises(Exception):m.publish(p,{'ok':False})
                with patch.object(m.old.previous,'bytes_in',return_value=m.NORMAL_CONTROL_LIMIT_BYTES):
                    q=c/'REFUSED.json.gz'
                    with self.assertRaises(Exception):m.publish(q,{'ok':True})
                    self.assertFalse(q.exists())
    def test_publication_rechecks_after_write(self):
        with tempfile.TemporaryDirectory() as directory:
            c=Path(directory).resolve();p=c/'POST.json.gz'
            with patch.object(m,'C',c),patch.object(m.old.previous,'bytes_in',side_effect=[0,m.NORMAL_CONTROL_LIMIT_BYTES]):
                with self.assertRaises(Exception):m.publish(p,{'ok':True})
            self.assertTrue(p.exists()) # failed evidence is retained, never removed or overwritten
    def test_audit_hook_blocks_every_child_and_signal(self):
        for event in ('subprocess.Popen','os.system','os.fork','os.forkpty','os.posix_spawn','os.exec','os.kill','os.killpg'):
            with self.subTest(event=event),self.assertRaises(Exception):m.no_process(event,())
        m.no_process('open',())
    def test_manifest_hash_uses_exact_frozen_recipe_encoding(self):
        value={'sample':1}
        with patch.object(m.builder,'source_plan',return_value=(value,{},{})):
            self.assertEqual(m.manifest_sha(),m.hashlib.sha256(m.recipe.canonical(value)).hexdigest())


class EntryTests(unittest.TestCase):
    def test_scoped_guard_rejects_native_and_deactivates_on_exception(self):
        hooks=[]
        with patch.object(m.sys,'addaudithook',side_effect=hooks.append):
            with self.assertRaisesRegex(RuntimeError,'fixture failure'):
                with m.childless_guard():
                    for event in ('subprocess.Popen','os.kill','os.posix_spawnp','pty.spawn'):
                        with self.assertRaises(ValueError):hooks[0](event,())
                    raise RuntimeError('fixture failure')
        hooks[0]('subprocess.Popen',())

    def test_run_tests_real_entry_resolves_guard_and_executes_suite(self):
        hooks=[];executed=[];published=[]
        class Fixture(unittest.TestCase):
            def runTest(self):
                executed.append(True)
                with self.assertRaises(ValueError):hooks[0]('subprocess.Popen',())
        suite=unittest.TestSuite([Fixture()])
        ids=m.draft.validation.runner_module.previous.suite_ids(suite)
        budget=types.SimpleNamespace(check=lambda:None,facts=lambda:{'fixture_budget':True})
        with tempfile.TemporaryDirectory() as directory:
            c=Path(directory).resolve()
            def capture(path,value,check):
                published.append((path,value));return fake_pin(path)
            saved_temp=tempfile.tempdir
            with patch.object(m,'C',c),patch.dict(m.PATHS,build=str(c/'owned-build')), \
                 patch.object(m,'current_sources',return_value=({},{})), \
                 patch.object(m,'frozen_basis',return_value=({},{})),patch.object(m,'pure_suite',return_value=suite), \
                 patch.object(m,'historical_test_ids',return_value=(ids,{})), \
                 patch.object(m.execution,'validate_dynamic_sources'),patch.object(m,'publish',side_effect=capture), \
                 patch.object(m.sys,'addaudithook',side_effect=hooks.append),contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(m.run_tests(budget),0)
            self.assertIs(tempfile.tempdir,saved_temp)
            self.assertFalse((c/'owned-build').exists())
            self.assertFalse((c/'tmp').exists())
        self.assertEqual(executed,[True]);self.assertEqual(len(hooks),1)
        self.assertEqual(published[0][1]['declared'],ids)
        self.assertEqual(published[0][1]['executed'],ids)
        self.assertEqual(published[0][1]['tests'],1)
        self.assertEqual(published[0][1]['status'],'PASS')
        self.assertIs(published[0][1]['compiler_started'],False)
        self.assertEqual(published[0][1]['fixture_workspace']['status'],'PASS_EMPTY_OWNED_DIRECTORIES_RECLAIMED')
        self.assertEqual(published[0][1]['fixture_workspace']['deleted_files'],0)
        hooks[0]('subprocess.Popen',())

    def test_external_fixture_scope_and_preexisting_build_refused(self):
        with patch.dict(m.PATHS,build=str(m.ROOT/'forbidden-test-build')):
            with self.assertRaises(Exception):m.TestWorkspace(lambda:None)
        with tempfile.TemporaryDirectory() as directory:
            c=Path(directory).resolve()
            with patch.dict(m.PATHS,build=str(c)):
                with self.assertRaises(Exception):m.TestWorkspace(lambda:None)
            with patch.dict(m.PATHS,build=str(c/'owned-build')):
                owner=m.TestWorkspace(lambda:None)
                self.assertFalse(owner.path.is_relative_to(m.ROOT))
                self.assertEqual(owner.receipt['source_envelope_bytes'],32*m.MIB)
                owner.close();self.assertFalse(owner.root.exists())

    def test_fixture_remnants_or_replacement_are_never_deleted(self):
        with tempfile.TemporaryDirectory() as directory:
            c=Path(directory).resolve()
            with patch.dict(m.PATHS,build=str(c/'owned-build')):
                owner=m.TestWorkspace(lambda:None)
                evidence=owner.path/'kept';evidence.write_bytes(b'fixture')
                with self.assertRaises(Exception):owner.close()
                self.assertEqual(evidence.read_bytes(),b'fixture')
                evidence.unlink()
                (owner.root/'unknown').write_bytes(b'preserve')
                with self.assertRaises(Exception):owner.close()
                self.assertTrue(owner.path.exists())
                (owner.root/'unknown').unlink()
                before=owner.path_identity;owner.path_identity=[-1]*5
                with self.assertRaises(Exception):owner.close()
                self.assertTrue(owner.path.exists())
                owner.path_identity=before;owner.close()


class ContinuityTests(unittest.TestCase):
    def test_two_round_reserves_are_separate_and_not_refunded(self):
        b=base();b['values']['implementation_full_reserve_bytes']=m.MIB
        b['values']['implementation_remaining_bytes']=123
        original=copy.deepcopy(b)
        value=m.project_budget(b,m.zero_usage(),456)
        self.assertEqual(b,original)
        self.assertEqual(value['implementation_remaining_bytes'],m.MIB-456)
        self.assertEqual(value['additional_source_disk_reserve_bytes'],72*m.MIB)
        for key in ('old_build_slots_reused','old_output_reserves_reused'):
            bad=copy.deepcopy(b);bad[key]=True
            with self.assertRaises(Exception):m.project_budget(bad,m.zero_usage(),0)

    def test_source_cap_and_physical_cap_both_strict(self):
        for key,cap,gate in [(m.proposal.FIELDS[0],m.CAPS['fresh_bytes'],'fresh'),
                             (m.proposal.FIELDS[1],m.CAPS['source_bytes'],'source')]:
            b=base();projected=m.project_budget(b,m.zero_usage(),0)
            b['values'][key]+=cap-projected[key]
            self.assertFalse(m.project_budget(b,m.zero_usage(),0)['gates'][gate])

    def test_new_roots_are_distinct_from_all_retained_roots(self):
        b=base()
        for path in (m.PATHS['control'],m.PATHS['control']+'/nested',
                     str(Path(m.PATHS['export']).parent),'//invalid/root'):
            bad=list(b['root_paths']);bad[0]=path
            with self.subTest(path=path),self.assertRaises(Exception):m.complete_roots(bad)
        self.assertEqual(m.complete_roots(b['root_paths'])[:186],b['root_paths'])

    def test_terminal_refuses_success_relabelling_or_open_session(self):
        rp=fake_pin('/fixture/report.json.gz')
        row=dict(exit_code=1,output=json.dumps(dict(status='FAIL',report_pin=rp)))
        with patch.object(m,'read',return_value=({'calls':[row]},fake_pin('/fixture/tool.json'))):
            m.closed_terminal(Path('/fixture/tool.json'),rp,'FAIL',1,lambda:None)
            with self.assertRaises(Exception):m.closed_terminal(Path('/fixture/tool.json'),rp,'PASS',0,lambda:None)
            row['session_id']=9
            with self.assertRaises(Exception):m.closed_terminal(Path('/fixture/tool.json'),rp,'FAIL',1,lambda:None)

    def test_frozen_failure_and_patch_anchors_are_distinct_from_new_scope(self):
        gate,gp=m.read(m.prior.C/'BUILD_GATE.json.gz')
        final,fp=m.read(m.COMPLETION)
        saved,dp=m.read(m.DRAFT)
        header,hp=m.read(m.prior.C/'OTOOL_HEADER_REVIEW.json.gz')
        self.assertEqual(gp['sha256'],m.GATE_SHA)
        self.assertEqual(fp['sha256'],m.COMPLETION_SHA)
        self.assertEqual(dp['sha256'],m.DRAFT_SHA)
        self.assertEqual(hp['sha256'],m.HEADER_SHA)
        self.assertEqual(gate['status'],'FAIL_BUILD_RETAINED_NO_TRANSPORT')
        self.assertFalse(final['complete_build_passed'])
        self.assertFalse(final['original_clock_resumed'])
        self.assertEqual(m.digest(gate['source_pins']),m.OLD_SOURCE_SHA)
        self.assertEqual(len(gate['source_pins']),161)
        self.assertEqual(saved['new_paths'],m.PATHS)
        self.assertEqual(saved['proposed_caps'],m.CAPS)
        self.assertEqual(header['test_count'],135)
        self.assertEqual(header['candidate_source']['candidate_sha256'],m.RECIPE_SHA)
        self.assertEqual(len(m.NEW_SOURCE_NAMES),10)

    def test_retained_186_recomputed_with_original_eight_actual_bytes(self):
        old_names={str(m.ROOT/n):fake_pin(m.ROOT/n,11) for n in m.prior.NEW_SOURCE_NAMES}
        extra={str(m.ROOT/n):fake_pin(m.ROOT/n,99) for n in m.NEW_SOURCE_NAMES}
        source={**old_names,**extra};u=m.zero_usage();b={'root_paths':['r']}
        roots=['retained']*186;expected={'unchanged':True}
        with patch.object(m.prior,'retained_resources',return_value=b), \
             patch.object(m.prior,'scan_roles',return_value=u), \
             patch.object(m.prior,'project_budget',return_value=expected) as project, \
             patch.object(m.proposal,'roots',return_value=roots):
            result=m.retained_resources(source,lambda:None)
        project.assert_called_once_with(b,u,88)
        self.assertEqual(result['values'],expected)
        self.assertEqual(result['retained_implementation_actual_bytes'],88)
        self.assertEqual(result['root_paths'],roots)
        self.assertFalse(result['old_build_slots_reused'])


if __name__=='__main__':unittest.main()
