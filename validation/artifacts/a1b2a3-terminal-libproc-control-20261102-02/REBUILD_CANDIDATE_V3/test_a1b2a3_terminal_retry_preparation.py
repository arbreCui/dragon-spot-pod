"""Memory-only regressions for conserved parent accounting and preparation."""
from copy import deepcopy
from contextlib import contextmanager
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import a1b2a3_terminal_retry_resources as r
import a1b2a3_terminal_retry_preparation as p


def pin(name,size=1):
    return dict(path=str(name),size_bytes=size,sha256='a'*64,identity=[1,2,33188,1,size,3,3])


def sources():
    original={str(r.ROOT/'synthetic'/('source-'+str(i)+('.f' if i==0 else '.py'))):
              pin(r.ROOT/'synthetic'/('source-'+str(i)+('.f' if i==0 else '.py'))) for i in range(r.OLD_SOURCE_COUNT)}
    return original,dict(original,**{name:pin(name,2) for name in r.new_source_paths()})


def clean():
    return dict(forecast=dict(values=dict(r.INHERITED_VALUES,projected_free_after_reserves_bytes=40*2**30),
        gates=dict.fromkeys(('fresh','source','history','free','output','control','log'),True)),
        fd_observation=dict(bytes=0),filesystem_free_bytes=80*2**30)


def forecast(value=None,**kwargs):
    return r.forecast(clean() if value is None else value,current_free=kwargs.pop('current_free',80*2**30),
        materialized_delta=kwargs.pop('materialized_delta',0),open_unlinked_bytes=kwargs.pop('open_unlinked_bytes',0),**kwargs)


def budget():
    return dict(elapsed_seconds=2.,worker_elapsed_seconds=1.,peak_rss_bytes=10*2**20,
        wall_cap_seconds=300,work_cap_seconds=290,rss_cap_bytes=512*2**20,threads=1,
        worker_cap_seconds=None,finalization_only=False)


def boundary(*,append=False,mutable=('REBUILD_02',)):
    return dict(root='/synthetic/parent',files={'old.txt':pin('/synthetic/parent/old.txt')},
        directories={'.':[1,2,16832,501,20],'old-dir':[1,3,16832,1,64,4,4]},children=['old-dir','old.txt'],
        mutable_children=list(mutable),append_only=append)


def native_pin_fixture(tools,aliases,**after):
    archived=dict(document_pin=pin(r.DOC),retention_pin=pin('/saved/RETENTION.json.gz'),
        archive_pin=pin('/saved/archive.tar.xz'),base_archive_pin=pin('/saved/base.tar.xz'),
        all_original_bytes_verified=True)
    retained=dict(old215=dict(archived_document=archived))
    original=dict(resources=dict(tool_pins=deepcopy(tools),tool_aliases=deepcopy(aliases),retained=retained))
    value=dict(tool_pins=deepcopy(tools),tool_aliases=deepcopy(aliases),resource_after=dict(
        tool_pins=deepcopy(tools),tool_aliases=deepcopy(aliases),document_pin=pin(r.DOC),
        retained=dict(original_retained=deepcopy(retained),failed_boundary_sha256='b'*64,
            old_root_count=225,all_original_roots_and_reserves_retained=True,readonly_export_unchanged=True),**after),
        resource_before_pin=pin('/saved/before-resources.json.gz'))
    return original,value


@contextmanager
def historical_document_mocks(original):
    """These tool tests retain ordinary-pin rules; archive bytes have separate tests."""
    base=dict(clean_report=original)
    with patch.object(r,'frozen_basis',return_value=(base,{})),\
         patch.object(r,'validate_collected',side_effect=lambda value,basis:value) as collected,\
         patch.object(p,'read',return_value=(dict(document_pin=pin(r.DOC)),pin('/saved/before-resources.json.gz'))),\
         patch.object(p,'validate_archived_document_record',side_effect=lambda record,expected,check:record['document_pin']),\
         patch.object(p,'validate_native_document_archive',side_effect=lambda document,check:dict(
             document_pin=document,retention_pin=pin('/saved/native-document-retention.json.gz'),
             archive_pin=pin('/saved/native-document.md.gz'))):
        yield collected


class ParentAccountingTests(unittest.TestCase):
    def test_complete_control_growth_is_charged_without_other_changes(self):
        value=forecast();self.assertTrue(all(value['gates'].values()))
        for key,wanted in r.FIXED_VALUES.items():self.assertEqual(value['values'][key],wanted)
        self.assertEqual(value['root_count'],225)
        for key in ('added_physical_bytes','added_source_bytes','added_history_bytes'):
            self.assertEqual(value[key],2*r.MIB)
        for key in ('added_output_reserve_bytes','source_cap_delta_bytes','fresh_cap_delta_bytes'):
            self.assertEqual(value[key],0)
        self.assertEqual(value['values']['projected_free_after_reserves_bytes'],40*2**30-2*r.MIB)

    def test_materialization_offsets_real_free_once(self):
        value=forecast(current_free=80*2**30-1234,materialized_delta=1234)
        self.assertEqual(value['values']['projected_free_after_reserves_bytes'],40*2**30-2*r.MIB)
        self.assertEqual(value['values']['projected_fresh_bytes'],r.FIXED_VALUES['projected_fresh_bytes'])

    def test_exact_control_allocation_preserves_all_other_roots_and_caps(self):
        self.assertEqual(r.CAPS,dict(fresh_bytes=9*2**30,source_bytes=591*r.MIB))
        self.assertEqual(r.PHYSICAL,dict(r.old.PHYSICAL,control=7*r.MIB))
        self.assertEqual(r.SOURCE,dict(r.old.SOURCE,control=7*r.MIB))
        self.assertEqual(r.old.PHYSICAL['control'],5*r.MIB)
        self.assertEqual(r.old.SOURCE['control'],5*r.MIB)
        self.assertEqual(r.ACCOUNTING_PATHS,r.old.RESOURCE_PATHS)
        self.assertEqual(r.FIXED_VALUES,dict(projected_fresh_bytes=9640706266,
            projected_source_bytes=619708042,projected_history_bytes=57920643841))
        self.assertEqual(r.CAPS['fresh_bytes']-r.FIXED_VALUES['projected_fresh_bytes'],22970150)
        self.assertEqual(r.CAPS['source_bytes']-r.FIXED_VALUES['projected_source_bytes'],374)

    def test_growth_cannot_be_refunded_or_applied_to_an_already_grown_basis(self):
        value=forecast(current_free=80*2**30-2*r.MIB,materialized_delta=2*r.MIB)
        self.assertEqual(value['values']['projected_free_after_reserves_bytes'],40*2**30-2*r.MIB)
        charged=clean();charged['forecast']['values'].update(r.FIXED_VALUES)
        with self.assertRaises(ValueError):forecast(charged)
        tight=clean();tight['forecast']['values']['projected_free_after_reserves_bytes']=8*2**30+2*r.MIB-1
        self.assertFalse(forecast(tight)['gates']['free'])

    def test_expanded_control_still_accounts_full_parent_debt_and_final_reserve(self):
        rows={k:dict(path=v,bytes=1,source_bytes=1,files=1) for k,v in r.ACCOUNTING_PATHS.items()}
        rows['control'].update(bytes=6*r.MIB,source_bytes=6*r.MIB)
        self.assertEqual(r.validate_roles(rows),rows)
        effective=r.execution_budget_from_usage(dict(build=14672704,control=6*r.MIB))
        self.assertEqual(effective['execution_envelopes']['control'],r.MIB)
        self.assertEqual(effective['source_envelopes']['control'],r.MIB)
        self.assertEqual(effective['envelopes']['control_evidence_bytes'],r.MIB)
        self.assertEqual(p.FINAL_RECEIPT_RESERVE_BYTES,256*1024)
        self.assertEqual(p.NORMAL_CONTROL_LIMIT_BYTES,7*r.MIB-256*1024)
        rows['control'].update(bytes=7*r.MIB,source_bytes=7*r.MIB)
        with self.assertRaises(ValueError):r.validate_roles(rows)

    def test_owned_unlinked_is_not_free_disk_credit(self):
        value=forecast(open_unlinked_bytes=200)
        self.assertEqual(value['values']['projected_fresh_bytes'],r.FIXED_VALUES['projected_fresh_bytes']+200)
        self.assertEqual(value['values']['projected_free_after_reserves_bytes'],40*2**30-2*r.MIB)

    def test_false_or_missing_inherited_gate_refused(self):
        for key in clean()['forecast']['gates']:
            for change in ('missing','false','integer'):
                value=clean()
                if change=='missing':del value['forecast']['gates'][key]
                else:value['forecast']['gates'][key]=False if change=='false' else 1
                with self.subTest(key=key,change=change),self.assertRaises(ValueError):forecast(value)

    def test_full_reservation_cannot_be_reduced(self):
        for key in r.FIXED_VALUES:
            value=clean();value['forecast']['values'][key]-=1
            with self.subTest(key=key),self.assertRaises(ValueError):forecast(value)

    def test_noninteger_observations_refused(self):
        for kwargs in ({'current_free':True},{'materialized_delta':False},{'open_unlinked_bytes':True}):
            with self.subTest(kwargs=kwargs),self.assertRaises(ValueError):forecast(**kwargs)

    def test_execution_children_are_not_new_roots(self):
        roots=list(r.ACCOUNTING_PATHS.values())+[f'/synthetic/root-{i}' for i in range(220)]
        base=dict(root_paths=sorted(roots));self.assertEqual(len(r.complete_roots(base)),225)
        bad=deepcopy(base);bad['root_paths'][-1]=r.PATHS['build']
        with self.assertRaises(ValueError):r.complete_roots(bad)

    def test_retained_plus_new_work_source_debt_is_full(self):
        result=r.execution_budget_from_usage(dict(build=14672704,control=900000))
        self.assertEqual(result['source_envelopes']['build'],18881728)
        self.assertEqual(result['envelopes']['build_tree_bytes'],512*r.MIB-14672704)
        self.assertEqual(result['source_envelopes']['control'],7*r.MIB-900000)
        self.assertEqual(result['execution_envelopes']['export'],0)
        self.assertEqual(result['envelopes']['export_bytes'],32*r.MIB)
        self.assertEqual(result['source_envelopes']['export'],32*r.MIB)
        self.assertEqual(result['source_envelopes']['candidate'],2*r.MIB)

    def test_outside_bytes_include_every_retained_file(self):
        outside={'build':dict(files={'a':pin('/a',100),'b':pin('/b',200)}),'control':dict(files={'c':pin('/c',300)})}
        value=r.execution_budget(outside)
        self.assertEqual(value['execution_outside_usage'],dict(build=300,control=300))
        for debt in ({'build':32*r.MIB,'control':1},{'build':0,'control':7*r.MIB-r.FINAL_RECEIPT_RESERVE_BYTES},
                     {'build':-1,'control':0},{'build':0,'control':True}):
            with self.subTest(debt=debt),self.assertRaises(ValueError):r.execution_budget_from_usage(debt)

    def test_nested_runtime_whitelist_is_exact(self):
        self.assertTrue(r.binary_eligible('build','REBUILD_02/runtime/Dragon'))
        self.assertTrue(r.binary_eligible('build','REBUILD_02/runtime/lib/libgfortran.5.dylib'))
        self.assertTrue(r.binary_eligible('build','REBUILD_02/source/Ganlib/src/foo.o'))
        for role,name in [('build','source/Ganlib/src/old.o'),('build','runtime/Dragon'),
                          ('build','REBUILD_02/runtime/unknown.dylib'),('build','OTHER/runtime/Dragon'),
                          ('control','REBUILD_02/runtime/Dragon'),('candidate','unexpected.o')]:
            with self.subTest(role=role,name=name):self.assertFalse(r.binary_eligible(role,name))

    def test_role_missing_duplicate_path_and_cap_equality_refused(self):
        rows={k:dict(path=v,bytes=1,source_bytes=1,files=1) for k,v in r.ACCOUNTING_PATHS.items()}
        self.assertEqual(r.validate_roles(rows),rows)
        for kind in ('missing','path','physical','source','boolean'):
            bad=deepcopy(rows)
            if kind=='missing':del bad['backup']
            elif kind=='path':bad['build']['path']=r.PATHS['build']
            elif kind=='physical':bad['build']['bytes']=r.PHYSICAL['build']
            elif kind=='source':bad['build']['bytes']=bad['build']['source_bytes']=r.SOURCE['build']
            else:bad['build']['source_bytes']=True
            with self.subTest(kind=kind),self.assertRaises(ValueError):r.validate_roles(bad)


class SourceAndRetentionTests(unittest.TestCase):
    def test_exact_mixed296_and38_retained_current_sources(self):
        old,new=sources();self.assertEqual(r.validate_source_union(old,new,modules=[]),new)
        self.assertEqual(len(new),334);self.assertEqual(len(r.new_source_paths()),38)

    def test_changed_old_missing_extra_and_path_mismatch_refused(self):
        old,new=sources()
        for kind in ('old','missing','extra','path'):
            bad=deepcopy(new)
            if kind=='old':bad[next(iter(old))]['sha256']='b'*64
            elif kind=='missing':del bad[next(iter(r.new_source_paths()))]
            elif kind=='extra':bad['/foreign.py']=pin('/foreign.py')
            else:bad[next(iter(old))]['path']='/foreign.py'
            with self.subTest(kind=kind),self.assertRaises(ValueError):r.validate_source_union(old,bad,modules=[])

    def test_real_import_list_is_checked_explicitly(self):
        old,new=sources();known=SimpleNamespace(__file__=next(iter(r.new_source_paths())))
        self.assertEqual(r.validate_source_union(old,new,modules=[known]),new)
        with self.assertRaises(ValueError):r.validate_source_union(old,new,modules=[SimpleNamespace(__file__=str(r.ROOT/'unknown.py'))])

    def test_failure_files_and_old_directory_identity_frozen(self):
        value=boundary();self.assertEqual(r.validate_snapshot(value,deepcopy(value)),value)
        for kind in ('content','deleted','directory','extra'):
            changed=deepcopy(value)
            if kind=='content':changed['files']['old.txt']['sha256']='b'*64
            elif kind=='deleted':changed['files'].clear()
            elif kind=='directory':changed['directories']['old-dir'][1]+=1
            else:changed['files']['unapproved']=pin('/synthetic/parent/unapproved')
            with self.subTest(kind=kind),self.assertRaises(ValueError):r.validate_snapshot(value,changed)

    def test_backup_only_allows_append_without_replacement(self):
        value=boundary(append=True,mutable=());changed=deepcopy(value)
        changed['files']['new']=pin('/synthetic/parent/new');changed['children'].append('new')
        self.assertEqual(r.validate_snapshot(value,changed),changed)
        changed['files']['old.txt']['identity'][1]+=1
        with self.assertRaises(ValueError):r.validate_snapshot(value,changed)

    def test_walk_permission_failure_is_never_silent(self):
        def denied(root,*,followlinks,onerror):
            self.assertFalse(followlinks);onerror(PermissionError('denied'));return iter(())
        with patch.object(Path,'resolve',lambda path:path),patch.object(Path,'is_dir',return_value=True),\
             patch.object(Path,'is_symlink',return_value=False),patch.object(r.os,'walk',side_effect=denied):
            with self.assertRaises(PermissionError):r.snapshot(Path('/synthetic/parent'))

    def previous_candidates(self):
        original,current=sources();kept=dict(original);records=[]
        kept.update({str(r.D/n):current[str(r.D/n)] for n in r.DIAGNOSTIC_SOURCE_NAMES})
        for folder in r.PREVIOUS_CANDIDATES:
            kept.update({str(folder/n):current[str(folder/n)] for n in r.NEW_SOURCE_NAMES})
            report=dict(status='PASS_EXIT_BOUNDARY_NATIVE_QUALIFICATION_NO_BUILD',failure=None,
                source_count=len(kept),source_pins=deepcopy(kept),source_closure_sha256=r.digest(kept),
                all_children_reaped=True,full_build_started=False,transport_started=False,budget=budget())
            rp=pin(folder/'EXIT_NATIVE_RESULT.json.gz');tp=pin(folder/'EXIT_NATIVE_RESULT_TOOL_RETURN.json')
            end=dict(status=report['status'],report_pin=rp,budget=budget())
            records.append(dict(folder=folder,report=report,rp=rp,tp=tp,end=end))
        return current,records

    def historical_reads(self,records):
        return [pair for row in records for pair in ((row['report'],row['rp']),({},row['tp']))]

    def test_actual_r1_r2_success_identities_remain_historical310_322(self):
        current,records=self.previous_candidates()
        with patch.object(r,'read',side_effect=self.historical_reads(records)),\
             patch.object(r.previous,'strict_terminal',side_effect=[row['end'] for row in records]),patch.object(r,'verify') as verified:
            observed=r.previous_candidate_evidence(current)
        self.assertEqual(verified.call_count,322)
        self.assertEqual(observed,{row['folder'].name:dict(report_pin=row['rp'],tool_pin=row['tp'],
            source_count=row['report']['source_count'],source_closure_sha256=row['report']['source_closure_sha256'],
            qualification_retained_as_history_only=True) for row in records})

    def test_either_historical_success_or_original_sources_cannot_be_relabelled(self):
        for index in (0,1):
            for change in ('count','missing','source','status','failure','reaped','build','transport','time','rss'):
                current,records=self.previous_candidates();report=records[index]['report'];end=records[index]['end']
                if change=='count':report['source_count']=334
                elif change=='missing':del report['source_pins'][next(iter(report['source_pins']))]
                elif change=='source':
                    report['source_pins'][next(iter(report['source_pins']))]['sha256']='b'*64
                    report['source_closure_sha256']=r.digest(report['source_pins'])
                elif change=='status':report['status']='FAILED_EXIT_BOUNDARY_NATIVE_NO_RETRY'
                elif change=='failure':report['failure']={'message':'retained failed read'}
                elif change=='reaped':report['all_children_reaped']=False
                elif change=='build':report['full_build_started']=True
                elif change=='transport':report['transport_started']=True
                elif change=='time':end['budget']['elapsed_seconds']=1.
                else:end['budget']['peak_rss_bytes']=1
                with self.subTest(index=index,change=change),patch.object(r,'read',side_effect=self.historical_reads(records)),\
                     patch.object(r.previous,'strict_terminal',side_effect=[row['end'] for row in records]),\
                     patch.object(r,'verify'),self.assertRaises(ValueError):r.previous_candidate_evidence(current)

    def test_both_historical_versions_are_required_at_their_original_paths(self):
        current,records=self.previous_candidates();reads=self.historical_reads(records)
        with patch.object(r,'read',side_effect=reads[:2]+[FileNotFoundError('R2 required')]),\
             patch.object(r.previous,'strict_terminal',return_value=records[0]['end']),patch.object(r,'verify'):
            with self.assertRaises(FileNotFoundError):r.previous_candidate_evidence(current)
        for index in (0,1):
            for key in ('rp','tp'):
                current,records=self.previous_candidates();records[index][key]=deepcopy(records[1-index][key])
                with self.subTest(index=index,key=key),patch.object(r,'read',side_effect=self.historical_reads(records)),\
                     patch.object(r.previous,'strict_terminal',side_effect=[row['end'] for row in records]),\
                     patch.object(r,'verify'),self.assertRaises(ValueError):r.previous_candidate_evidence(current)

    def test_retained_r2_bytes_cannot_be_recaptured_as_new_sources(self):
        current,records=self.previous_candidates()
        name=str(r.PREVIOUS_CANDIDATES[1]/r.NEW_SOURCE_NAMES[0]);current[name]['sha256']='c'*64
        with patch.object(r,'read',side_effect=self.historical_reads(records)),\
             patch.object(r.previous,'strict_terminal',side_effect=[row['end'] for row in records]),\
             patch.object(r,'verify'),self.assertRaises(ValueError):r.previous_candidate_evidence(current)


class PreparationTests(unittest.TestCase):
    def test_authority_binds_all_sources_and_both_path_layers(self):
        _,new=sources();value=p.authorization_template('Repair and fully rebuild within the same quota, read-only admission, no transport.',new)
        self.assertEqual(p.validate_authorization(value,new),value)
        for kind in ('caps','paths','accounting','source','scope','transport'):
            bad=deepcopy(value)
            if kind=='caps':bad['approved_caps']['source_bytes']+=1
            elif kind=='paths':bad['paths']['build']=r.ACCOUNTING_PATHS['build']
            elif kind=='accounting':bad['accounting_paths']['build']=r.PATHS['build']
            elif kind=='source':bad['source_pins'][next(iter(new))]['sha256']='b'*64
            elif kind=='scope':bad['scope']=str(r.PARENT_C)
            else:bad['transport_authorized']=True
            with self.subTest(kind=kind),self.assertRaises(ValueError):p.validate_authorization(bad,new)

    def test_no_authorization_cannot_prepare(self):
        _,new=sources()
        with patch.object(p,'current_sources',return_value=(new,{})),patch.object(p,'read',side_effect=FileNotFoundError('authority')):
            with self.assertRaises(FileNotFoundError):p.prepare(operation='build',owner_started=1.)

    def test_actual_failed_terminal_is_not_qualification(self):
        rp=pin('/saved/BUILD_GATE.json.gz');gate=dict(status='FAIL_BUILD_RETAINED_NO_TRANSPORT',owner_started=1.,owner_pid=12,
            elapsed_seconds=2.,peak_process_tree_bytes=100,all_children_reaped=True,transport_started=False)
        end=dict(gate,report_pin=rp,publication_complete=True,finalization_error=None)
        tool=dict(calls=[dict(output='',session_id=3),dict(exit_code=1,output=json.dumps(end))])
        self.assertEqual(r.failed_terminal(tool,rp,gate),end)
        for key,value in [('exit_code',0),('exit_code',True),('session_id',3)]:
            bad=deepcopy(tool);bad['calls'][-1][key]=value
            with self.subTest(key=key,value=value),self.assertRaises(ValueError):r.failed_terminal(bad,rp,gate)
        bad=deepcopy(gate);bad['all_children_reaped']=False
        with self.assertRaises(ValueError):r.failed_terminal(tool,rp,bad)

    def test_failure_readback_preserves_error_dictionary_not_success(self):
        gp,tp=pin('/saved/BUILD_GATE.json.gz'),pin('/saved/BUILD_TOOL_RETURN.json')
        gate=dict(failure=dict(type='Refusal',message='ESRCH task read contradicted by existing PID',errno=None))
        value=dict(build_gate_pin=gp,build_tool_pin=tp,failure_preserved=deepcopy(gate['failure']),
            original_sources_unchanged=True,complete_build_succeeded=False,host_admitted=False,transport_started=False)
        self.assertEqual(r.validate_failure_review(value,gate,gp,tp),value)
        for key,changed in [('failure_preserved',True),('failure_preserved',{}),
                            ('failure_preserved',dict(gate['failure'],message='different failure')),
                            ('complete_build_succeeded',True),('host_admitted',True),('transport_started',True)]:
            bad=deepcopy(value);bad[key]=changed
            with self.subTest(key=key,changed=changed),self.assertRaises(ValueError):r.validate_failure_review(bad,gate,gp,tp)

    def test_budget_uses_build_phase_fields_and_actual_publication(self):
        _,new=sources();ids=['synthetic.test_one']
        value=dict(status=p.PURE_STATUS,source_count=334,source_pins=new,source_closure_sha256=p.digest(new),
            declared=ids,executed=ids,count=1,failures=0,errors=0,skipped=0,compiler_started=False,transport_started=False,budget=budget())
        end=dict(status=p.PURE_STATUS,budget=budget())
        with patch.object(p,'expected_pure_ids',return_value=ids):
            self.assertEqual(p.validate_qualified_report(value,end,new),value)
            for key in ('elapsed_seconds','peak_rss_bytes'):
                bad=deepcopy(end);bad['budget'][key]/=2
                with self.subTest(key=key),self.assertRaises((ValueError,RuntimeError)):p.validate_qualified_report(value,bad,new)
            bad=deepcopy(value);bad['budget']={'host_seconds':300,'rss_bytes':512*r.MIB,'threads':1}
            with self.assertRaises((ValueError,KeyError,RuntimeError)):p.validate_qualified_report(bad,end,new)

    def test_pure_coverage_and_transport_flags_cannot_be_relabelled(self):
        _,new=sources();ids=['synthetic.test_one']
        good=dict(status=p.PURE_STATUS,source_count=334,source_pins=new,source_closure_sha256=p.digest(new),
            declared=ids,executed=ids,count=1,failures=0,errors=0,skipped=0,compiler_started=False,transport_started=False,budget=budget())
        with patch.object(p,'expected_pure_ids',return_value=ids):
            for key,val in [('executed',[]),('skipped',1),('transport_started',True),('compiler_started',True),('source_count',296)]:
                bad=deepcopy(good);bad[key]=val
                with self.subTest(key=key),self.assertRaises(ValueError):p.validate_qualified_report(bad,dict(status=p.PURE_STATUS,budget=budget()),new)

    def test_only_two_exact_document_roles_are_historical(self):
        doc=pin(r.DOC);other=pin('/saved/native.log');same_doc_elsewhere=deepcopy(doc)
        tools={role:pin('/system/'+role) for role in p.TOOL_ROLES}
        aliases={role:item['path'] for role,item in tools.items()}
        original,value=native_pin_fixture(tools,aliases,actual_evidence_pin=pin('/saved/evidence.json'))
        value['log_pin']=other
        seen=[];verified_tools=[]
        def checked(item,check,*,tool=False):
            (verified_tools if tool else seen).append((item,tool) if tool else item)
        with patch.object(p,'verify',side_effect=checked),historical_document_mocks(original) as collected:
            self.assertEqual(p.verify_native_qualification_pins(value,clean_report=original),doc)
            self.assertEqual(collected.call_count,2)
            collected.assert_any_call(value['resource_after'],dict(clean_report=original))
            successful_seen=list(seen);successful_tools=list(verified_tools)
            for location in ('top','after'):
                bad=deepcopy(value)
                (bad if location=='top' else bad['resource_after'])['another_document_pin']=same_doc_elsewhere
                with self.subTest(location=location),self.assertRaisesRegex(ValueError,'unrecognized document pin'):
                    p.verify_native_qualification_pins(bad,clean_report=original)
        expected_archives=original['resources']['retained']['old215']['archived_document']
        ordinary_expected=[other,value['resource_after']['actual_evidence_pin'],value['resource_before_pin'],
            *(expected_archives[k] for k in ('retention_pin','archive_pin','base_archive_pin'))]
        self.assertCountEqual(successful_seen,ordinary_expected)
        self.assertNotIn(doc,seen)
        self.assertEqual(successful_tools,[(item,True) for item in tools.values()]*2)
        for field,changed in [('path','/foreign.md'),('sha256','z'*64),('size_bytes',True),
                              ('identity',[1,2,16832,1,1,3,3])]:
            bad=deepcopy(value);bad['resource_after']['document_pin'][field]=changed
            with self.subTest(field=field),historical_document_mocks(original),self.assertRaises(ValueError):
                p.verify_native_qualification_pins(bad,clean_report=original)

    def test_exact_system_hardlinks_use_tools_only_at_two_fixed_maps(self):
        tools={role:pin('/system/'+role) for role in p.TOOL_ROLES}
        for item in tools.values():item['identity'][3]=2
        aliases={role:item['path'] for role,item in tools.items()}
        original,value=native_pin_fixture(tools,aliases,source_pins={'one':pin('/saved/source.py')})
        value['log_pin']=pin('/saved/native.log')
        calls=[]
        def checked(item,check,*,tool=False):
            calls.append((item['path'],tool))
            if item['identity'][3]!=1 and not tool:raise ValueError('ordinary hardlink')
        with patch.object(p,'verify',side_effect=checked),historical_document_mocks(original):
            p.verify_native_qualification_pins(value)
            self.assertEqual(sum(tool for _,tool in calls),22)
            ordinary=[name for name,tool in calls if not tool]
            for name in ('/saved/native.log','/saved/source.py'):self.assertEqual(ordinary.count(name),1)
            for location in ('top','after'):
                bad=deepcopy(value)
                (bad if location=='top' else bad['resource_after'])['unadmitted_tool_pin']=next(iter(tools.values()))
                with self.subTest(location=location),self.assertRaisesRegex(ValueError,'ordinary hardlink'):
                    p.verify_native_qualification_pins(bad,clean_report=original)

    def test_native_tool_maps_cannot_differ_from_complete_clean296(self):
        tools={role:pin('/system/'+role) for role in p.TOOL_ROLES}
        aliases={role:item['path'] for role,item in tools.items()}
        original,good=native_pin_fixture(tools,aliases)
        for location in ('top','after'):
            for change in ('missing','extra','sha','path','identity','alias'):
                bad=deepcopy(good);container=bad if location=='top' else bad['resource_after'];mapping=container['tool_pins']
                role=next(iter(mapping))
                if change=='missing':del mapping[role]
                elif change=='extra':mapping['foreign']=pin('/system/foreign')
                elif change=='sha':mapping[role]['sha256']='b'*64
                elif change=='path':mapping[role]['path']='/system/foreign'
                elif change=='alias':container['tool_aliases'][role]='/system/foreign'
                else:mapping[role]['identity'][1]+=1
                with self.subTest(location=location,change=change),historical_document_mocks(original),self.assertRaises(ValueError):
                    p.verify_native_qualification_pins(bad,clean_report=original)
        bad_clean=deepcopy(original);del bad_clean['resources']['tool_pins'][next(iter(tools))]
        with historical_document_mocks(bad_clean),self.assertRaises(ValueError):
            p.verify_native_qualification_pins(good,clean_report=bad_clean)

    def test_live_tool_change_still_refuses(self):
        tools={role:pin('/system/'+role) for role in p.TOOL_ROLES}
        aliases={role:item['path'] for role,item in tools.items()}
        original,value=native_pin_fixture(tools,aliases)
        with patch.object(p,'verify',side_effect=ValueError('actual tool identity changed')),historical_document_mocks(original):
            with self.assertRaisesRegex(ValueError,'actual tool identity changed'):
                p.verify_native_qualification_pins(value,clean_report=original)

    def test_launch_has_exact_child_and_parent_provenance(self):
        prep_pin=pin(p.operation_path('PREPARATION'));source_pin=pin(r.HERE/'process_exit_observer.py')
        with patch.object(p,'environment',return_value={'test':'fixed'}):
            launch=dict(schema=p.LAUNCH_SCHEMA,operation='build',owner_started=1.,owner_pid=9,preparation_pin=prep_pin,
                limits=p.LIMITS,paths=p.PATHS,accounting_paths=p.ACCOUNTING_PATHS,transport_started=False,
                environment={'test':'fixed'},source_closure_sha256='a'*64,observer_policy=p.OBSERVER_POLICY,
                observer_source_pin=source_pin,observer_qualification_pin=pin(r.HERE/'EXIT_NATIVE_RESULT.json.gz'),
                observer_qualification_tool_pin=pin(r.HERE/'EXIT_NATIVE_RESULT_TOOL_RETURN.json'),
                failure_boundary_pin=pin(r.BASELINE),readonly_export_pin=pin(r.EXPORT_MANIFEST),
                source_envelopes=p.SOURCE_ENVELOPES,execution_envelopes=dict(export=0,build=1,candidate=1,control=1))
            self.assertEqual(p.validate_launch(launch,operation='build',owner_started=1.,owner_pid=9,preparation_pin=prep_pin),launch)
            for kind in ('missing','parent','export','owner'):
                bad=deepcopy(launch)
                if kind=='missing':del bad['failure_boundary_pin']
                elif kind=='parent':bad['accounting_paths']['build']=p.PATHS['build']
                elif kind=='export':bad['execution_envelopes']['export']=1
                else:bad['owner_started']=2.
                with self.subTest(kind=kind),self.assertRaises(ValueError):p.validate_launch(bad,operation='build',owner_started=1.)


if __name__=='__main__':unittest.main()
