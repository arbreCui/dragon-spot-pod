"""Memory-only checks for the nested rebuild budget and immutable evidence roles."""
from copy import deepcopy
import hashlib
import io
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import a1b2a3_terminal_audit_resources as r
import a1b2a3_terminal_audit_preparation as p
import process_audit_native_validation as n
from a1b2a3_identity_recertification import Refusal


def pin(path,size=1):
    return dict(path=str(path),size_bytes=size,sha256='a'*64,identity=[1,2,33188,1,size,3,3])


def sources():
    original={str(r.ROOT/'synthetic'/('old-'+str(i)+'.py')):pin(r.ROOT/'synthetic'/('old-'+str(i)+'.py')) for i in range(392)}
    return original,dict(deepcopy(original),**{name:pin(name,2) for name in r.new_source_paths()})


def clean():
    return dict(forecast=dict(values=dict(r.FIXED_VALUES,projected_free_after_reserves_bytes=40*2**30),
        gates=dict.fromkeys(('fresh','source','history','free','output','control','log'),True)),
        fd_observation=dict(bytes=0),filesystem_free_bytes=80*2**30)


def debt():
    return dict(build=dict(bytes=55130410,source_bytes=44295570,files=5215),
        control=dict(bytes=18075749,source_bytes=18075749,files=427),
        backup=dict(bytes=5734740,source_bytes=5734740,files=37))


def outside():
    rows={}
    for role in r.CHILD_PATHS:
        root=r.ACCOUNTING_PATHS[role]
        rows[role]=dict(root=root,mutable_children=[r.MUTABLE_RELATIVE],append_only=False,
            files={'REBUILD_02/old.txt':pin(Path(root)/'REBUILD_02/old.txt',31)},
            directories={'.':[1,2,16877,501,20],'REBUILD_02':[1,3,16832,501,20],'REBUILD_02/REBUILD_03':[1,4,16832,501,20],'REBUILD_02/REBUILD_03/REBUILD_04':[1,5,16832,501,20]},
            children=['REBUILD_02'])
    return rows


def directory_anchor():
    raw=dict(retained_snapshots=outside(),source_pins={'original':pin('/original')})
    relative=str(Path(r.MUTABLE_RELATIVE).parent)
    stable=raw['retained_snapshots']['build']['directories'].pop(relative)
    rp,tp,ap,atp=[pin(path) for path in (r.CLEAN_REPORT,r.CLEAN_TOOL,r.DIRECTORY_ANCHOR,r.DIRECTORY_ANCHOR_TOOL)]
    rp['sha256']=r.CLEAN_SHA;ap['sha256']=r.DIRECTORY_ANCHOR_SHA;atp['sha256']=r.DIRECTORY_ANCHOR_TOOL_SHA
    proof=dict(schema=r.DIRECTORY_ANCHOR_SCHEMA,status=r.DIRECTORY_ANCHOR_STATUS,raw_clean_pin=rp,raw_clean_tool_pin=tp,
        parent_path=str(Path(r.PATHS['build']).parent),parent_relative=relative,before_absent=True,
        created_parent_identity=stable,created_parent_full_identity=stable[:3]+[2,64,10,10],children_at_creation=[],
        raw_snapshot_sha256=r.digest(raw['retained_snapshots']),raw_source_sha256=r.digest(raw['source_pins']),
        all_old_files_verified=True,all_other_snapshot_entries_unchanged=True,
        old_file_counts={role:len(row['files']) for role,row in raw['retained_snapshots'].items()},
        new_build_path=r.PATHS['build'],new_build_absent=True,candidate_path=r.PATHS['candidate'],current_candidate_absent=True,previous_attempt_pins=[])
    expected=deepcopy(raw['retained_snapshots']);expected['build']['directories'][relative]=stable
    proof['effective_snapshot_sha256']=r.digest(expected)
    return raw,rp,tp,proof,ap,atp


class DirectoryAnchorTests(unittest.TestCase):
    def test_one_explicit_empty_parent_derivation_preserves_raw_and_all_files(self):
        args=directory_anchor();raw=deepcopy(args[0]);value=r.derive_clean(*args);relative=args[3]['parent_relative']
        self.assertEqual(args[0],raw)
        for role,row in raw['retained_snapshots'].items():
            self.assertEqual(value['retained_snapshots'][role]['files'],row['files'])
            self.assertEqual(value['retained_snapshots'][role]['children'],row['children'])
        removed=deepcopy(value['retained_snapshots']);del removed['build']['directories'][relative]
        self.assertEqual(removed,raw['retained_snapshots'])
        self.assertEqual(value['derived_boundary']['raw_snapshot_sha256'],r.digest(removed))
        self.assertEqual(value['derived_boundary']['effective_snapshot_sha256'],r.digest(value['retained_snapshots']))
        self.assertEqual(value['derived_boundary']['anchor_pin'],args[4])

    def test_missing_or_unpinned_supplement_never_silently_repairs_clean(self):
        for index in (1,4,5):
            args=list(directory_anchor());args[index]=dict(args[index],sha256='0'*64)
            with self.subTest(index=index),self.assertRaises(Refusal):r.derive_clean(*args)
        args=list(directory_anchor());args[3]={}
        with self.assertRaises((Refusal,KeyError)):r.derive_clean(*args)

    def test_nonempty_parent_wrong_path_or_false_creation_claim_rejected(self):
        for key,value in (('children_at_creation',['file']),('parent_relative','REBUILD_02'),('parent_path','/elsewhere'),
                          ('before_absent',False),('new_build_absent',False),('current_candidate_absent',False),
                          ('all_other_snapshot_entries_unchanged',False),('all_old_files_verified',False)):
            args=list(directory_anchor());args[3][key]=value
            with self.subTest(key=key),self.assertRaises(Refusal):r.derive_clean(*args)

    def test_changed_raw_file_extra_or_preexisting_directory_rejected(self):
        for mutation in ('file','extra','preexisting','missing'):
            args=list(directory_anchor());row=args[0]['retained_snapshots']['build']
            if mutation=='file':next(iter(row['files'].values()))['sha256']='b'*64
            elif mutation=='extra':row['directories']['unexpected']=[1,9,16877,2,64,10,10]
            elif mutation=='preexisting':row['directories'][args[3]['parent_relative']]=args[3]['created_parent_identity']
            else:del row['directories']['REBUILD_02/REBUILD_03']
            with self.subTest(mutation=mutation),self.assertRaises(Refusal):r.derive_clean(*args)

    def test_live_outside_check_still_rejects_parent_or_original_file_drift(self):
        expected=r.derive_clean(*directory_anchor())['retained_snapshots']
        for mutation in ('directory','file','extra'):
            actual=deepcopy(expected)
            if mutation=='directory':actual['build']['directories'][str(Path(r.MUTABLE_RELATIVE).parent)][1]+=1
            elif mutation=='file':next(iter(actual['build']['files'].values()))['sha256']='b'*64
            else:actual['build']['directories']['unexpected']=[1,9,16877,2,64,10,10]
            with self.subTest(mutation=mutation),patch.object(r,'snapshot',side_effect=lambda root,*a,**kw:actual[next(k for k,v in r.ACCOUNTING_PATHS.items() if v==root)]),self.assertRaises(Refusal):
                r.verify_outside(expected,{})


class BudgetAndScopeTests(unittest.TestCase):
    def test_fixed_history_archives_recover_original_full_pins(self):
        origin=r.load_history_origin(r.load_clean()[0])
        self.assertEqual(origin['old402_pure_count'],1097)
        self.assertFalse(origin['old402_is_current_qualification'])
        for pin in origin['evidence_pins'].values():
            self.assertEqual(set(pin),{'path','sha256','size_bytes','identity'})

    def forecast(self,**kw):
        return r.forecast(clean(),current_free=kw.get('free',80*2**30),
            materialized_delta=kw.get('materialized',0),open_unlinked_bytes=kw.get('fd',0))

    def test_full_reserves_include_source_cap_delta_once(self):
        value=self.forecast();v=value['values']
        self.assertEqual(v['projected_fresh_bytes'],10313892058)
        self.assertEqual(v['projected_source_bytes'],721419914)
        self.assertEqual(v['projected_history_bytes'],59259675393)
        self.assertEqual(v['projected_free_after_reserves_bytes'],40*2**30-9*2**20-r.HISTORY_LOSS_BYTES)
        self.assertEqual(value['added_physical_bytes'],5*2**20)
        self.assertEqual(value['added_source_bytes'],5*2**20)
        self.assertEqual(value['source_cap_delta_bytes'],4*2**20)
        self.assertEqual(value['added_history_bytes'],9*2**20)
        self.assertEqual(value['fresh_cap_delta_bytes'],0)
        self.assertEqual(value['added_output_reserve_bytes'],0)
        self.assertEqual(value['added_native_reserve_bytes'],0)
        self.assertEqual(value['root_count'],228)
        self.assertEqual(r.CAPS,dict(fresh_bytes=10334765056,source_bytes=721420288))
        self.assertEqual(r.CAPS['fresh_bytes']-v['projected_fresh_bytes'],20872998)
        self.assertEqual(r.CAPS['source_bytes']-v['projected_source_bytes'],374)

    def test_missing_old205_payload_never_refunds_reserved_bytes(self):
        value=self.forecast(free=80*2**30+r.HISTORY_LOSS_BYTES)
        self.assertEqual(value['values']['projected_free_after_reserves_bytes'],40*2**30-9*2**20)
        self.assertEqual(value['missing_old205_payload_reserve_bytes'],282408127)
        self.assertEqual(value['missing_payload_in_materialized_delta_bytes'],0)
        for field in ('projected_fresh_bytes','projected_source_bytes','projected_history_bytes'):
            self.assertEqual(value['values'][field],self.forecast()['values'][field])

    def test_initial_materialization_changes_only_free_not_fresh_or_source(self):
        self.assertEqual(self.forecast()['values'],self.forecast(free=80*2**30-12345,materialized=12345)['values'])

    def test_unknown_unlinked_bytes_are_counted(self):
        self.assertEqual(self.forecast(fd=8192)['values']['projected_fresh_bytes'],10313892058+8192)

    def test_exact_saved_ledger_cannot_be_lowered(self):
        for field in r.FIXED_VALUES:
            altered=clean();altered['forecast']['values'][field]-=1
            with self.subTest(field=field),self.assertRaises(Refusal):
                r.forecast(altered,current_free=80*2**30,materialized_delta=0,open_unlinked_bytes=0)

    def test_every_inherited_gate_is_strict_true(self):
        for gate in clean()['forecast']['gates']:
            for rejected in (False,1):
                altered=clean();altered['forecast']['gates'][gate]=rejected
                with self.subTest(gate=gate,value=rejected),self.assertRaises(Refusal):
                    r.forecast(altered,current_free=80*2**30,materialized_delta=0,open_unlinked_bytes=0)

    def test_boolean_accounting_values_rejected(self):
        for key in ('current_free','materialized_delta','open_unlinked_bytes'):
            kw=dict(current_free=80*2**30,materialized_delta=0,open_unlinked_bytes=0);kw[key]=True
            with self.subTest(key=key),self.assertRaises((Refusal,ValueError)):r.forecast(clean(),**kw)

    def test_nested_execution_paths_do_not_add_billing_roots(self):
        for role in ('build','control'):
            self.assertEqual(Path(r.PATHS[role]).relative_to(r.ACCOUNTING_PATHS[role]),Path('REBUILD_02/REBUILD_03/REBUILD_04/REBUILD_05'))
        self.assertEqual(r.BACKUP.relative_to(r.ACCOUNTING_PATHS['backup']),Path('REBUILD_02/REBUILD_03/REBUILD_04/REBUILD_05'))
        self.assertEqual(r.NEW_RESOURCE_PATHS,{})
        self.assertEqual(r.FINAL_RECEIPT_RESERVE_BYTES,256*1024)

    def test_child_budget_keeps_all_failed_source_copies(self):
        value=r.execution_budget_from_usage(debt())
        self.assertEqual(value['execution_envelopes']['build'],481740502)
        self.assertEqual(value['source_envelopes']['build'],22813294)
        self.assertEqual(value['execution_envelopes']['control'],8925083)
        self.assertEqual(value['execution_envelopes']['export'],0)
        self.assertEqual(value['source_envelopes']['export'],32*2**20)
        self.assertEqual(value['source_envelopes']['candidate'],2*2**20)
        self.assertEqual(value['execution_envelopes']['candidate'],96*2**20)

    def test_extra_missing_or_invalid_debt_rejected(self):
        cases=[]
        value=debt();del value['backup'];cases.append(value)
        value=debt();value['extra']=dict(value['build']);cases.append(value)
        for key in ('bytes','source_bytes','files'):
            value=debt();value['build'][key]=True;cases.append(value)
        value=debt();value['control']['source_bytes']-=1;cases.append(value)
        value=debt();value['build']['source_bytes']=64*2**20;cases.append(value)
        for value in cases:
            with self.subTest(value=value),self.assertRaises((Refusal,ValueError)):r.execution_budget_from_usage(value)

    def test_complete_parent_caps_match_native_worker_and_supervisor(self):
        import prefix_forward_terminal_audit_supervisor as s
        self.assertEqual(s.MONITOR_ENVELOPES,r.PHYSICAL)
        self.assertEqual(s.MONITOR_SOURCE_ENVELOPES,r.SOURCE)
        self.assertEqual(p.PHYSICAL_ALL,r.PHYSICAL)
        self.assertEqual(p.SOURCE_ALL,r.SOURCE)
        self.assertEqual(n.CAPS,r.CAPS)


class SourceAndBoundaryTests(unittest.TestCase):
    def test_532KiB_implementation_allocation_does_not_raise_global_caps(self):
        original,union=sources();name=next(iter(r.implementation_source_paths()))
        union[name]['size_bytes']=500*1024+100
        union[name]['identity'][4]=union[name]['size_bytes']
        self.assertEqual(len(r.validate_source_union(original,union,modules=[])),405)
        self.assertEqual(r.IMPLEMENTATION_BOUND,532*1024)
        self.assertEqual(r.PHYSICAL['control'],103*2**20//4)
        self.assertEqual(r.SOURCE['control'],103*2**20//4)
        self.assertEqual(r.CAPS,dict(fresh_bytes=10334765056,source_bytes=721420288))

    def test_frozen392_plus_exact_implementation10_and_history3(self):
        original,union=sources()
        self.assertEqual(len(r.validate_source_union(original,union,modules=[])),405)
        self.assertEqual(len(r.NEW_SOURCE_NAMES),10)
        union[next(iter(original))]['sha256']='b'*64
        with self.assertRaises(Refusal):r.validate_source_union(original,union,modules=[])

    def test_history_sources_have_a_separate_complete_bound(self):
        original,union=sources();self.assertEqual(len(r.implementation_source_paths()),10)
        self.assertEqual(len(r.history_source_paths()),3);self.assertEqual(len(r.new_source_paths()),13)
        name=next(iter(r.history_source_paths()));union[name]['size_bytes']=r.HISTORY_SOURCE_BOUND
        with self.assertRaises(Refusal):r.validate_source_union(original,union,modules=[])
        original,union=sources();del union[name]
        with self.assertRaises(Refusal):r.validate_source_union(original,union,modules=[])

    def test_mixed_fortran_source_preserved(self):
        original,union=sources();oldname=next(iter(original));row=original.pop(oldname);union.pop(oldname)
        name=oldname[:-3]+'.f';row['path']=name;original[name]=row;union[name]=deepcopy(row)
        self.assertEqual(len(r.validate_source_union(original,union,modules=[])),405)

    def test_undeclared_import_missing_and_overlarge_source_rejected(self):
        original,union=sources()
        with self.assertRaises(Refusal):r.validate_source_union(original,union,modules=[SimpleNamespace(__file__=str(r.ROOT/'unlisted.py'))])
        name=next(iter(r.implementation_source_paths()));union[name]['size_bytes']=r.IMPLEMENTATION_BOUND
        with self.assertRaises(Refusal):r.validate_source_union(original,union,modules=[])
        del union[name]
        with self.assertRaises(Refusal):r.validate_source_union(original,union,modules=[])

    def test_absolute_and_resolved_import_roles_both_remain_declared(self):
        original,union=sources()
        for visible,resolved in ((Path('/outside/alias.py'),r.ROOT/'unlisted.py'),
                                 (r.ROOT/'unlisted.py',Path('/outside/target.py'))):
            with self.subTest(visible=visible),patch.object(Path,'resolve',return_value=resolved),self.assertRaises(Refusal):
                r.validate_source_union(original,union,modules=[SimpleNamespace(__file__=str(visible))])

    def test_only_deep_child_is_mutable(self):
        rows=outside();r.validate_snapshots_shape(rows)
        r.validate_outside_shape(rows,{})
        for bad in ('REBUILD_02','REBUILD_02/REBUILD_03','REBUILD_02/REBUILD_03/REBUILD_04','REBUILD_02/REBUILD_03/REBUILD_04/REBUILD_05','REBUILD_02/REBUILD_03/REBUILD_04/REBUILD_05/leak','../escape'):
            altered=deepcopy(rows)
            if bad in r.STABLE_ANCESTORS:altered['build']['mutable_children']=[bad]
            else:altered['build']['files'][bad]=pin(Path(r.ACCOUNTING_PATHS['build'])/bad)
            with self.subTest(bad=bad),self.assertRaises(Refusal):r.validate_snapshots_shape(altered)

    def test_only_four_ancestors_have_stable_directory_identity(self):
        rows=outside();rows['build']['directories']['REBUILD_02/finished']=[1,4,16877,2,2,3,3]
        r.validate_snapshots_shape(rows)
        for name in ('.','REBUILD_02','REBUILD_02/REBUILD_03','REBUILD_02/REBUILD_03/REBUILD_04','REBUILD_02/finished'):
            altered=deepcopy(rows);altered['build']['directories'][name].pop()
            with self.subTest(name=name),self.assertRaises(Refusal):r.validate_snapshots_shape(altered)

    def test_original_build_binary_credit_requires_exact_pin_and_header(self):
        rows=outside();root=Path(r.ACCOUNTING_PATHS['build']);name='REBUILD_02/src/unit.o';item=pin(root/name,64)
        rows['build']['files'][name]=item
        binaries={item['path']:dict(pin=item,header8_hex=b'\xcf\xfa\xed\xfe\x0c\x00\x00\x01'.hex())}
        value=r.validate_outside_shape(rows,binaries)
        self.assertEqual(value['build'],dict(bytes=95,source_bytes=31,files=2))
        for changed in ('pin','header','role'):
            bad=deepcopy(binaries);altered=deepcopy(rows)
            if changed=='pin':bad[item['path']]['pin']['sha256']='b'*64
            elif changed=='header':bad[item['path']]['header8_hex']='00'*8
            else:
                del altered['build']['files'][name]
                fake=pin(Path(r.ACCOUNTING_PATHS['control'])/name,64);altered['control']['files'][name]=fake
                bad={fake['path']:dict(pin=fake,header8_hex=b'!<arch>\n'.hex())}
            with self.subTest(changed=changed),self.assertRaises(Refusal):r.validate_outside_shape(altered,bad)

    def test_runtime_credit_is_exact_five_prefixes(self):
        io_module=r.old.old.old.historical.historical.old.previous
        runtime=next(iter(io_module.frozen.RUNTIME_NAMES))
        for prefix in ('','REBUILD_02/','REBUILD_02/REBUILD_03/','REBUILD_02/REBUILD_03/REBUILD_04/','REBUILD_02/REBUILD_03/REBUILD_04/REBUILD_05/'):
            self.assertTrue(r.binary_eligible('build',prefix+'runtime/'+runtime))
        for name in ('REBUILD_02/REBUILD_03/runtime/fake.dylib','OTHER/runtime/'+runtime,'REBUILD_02/src/unit.f'):
            self.assertFalse(r.binary_eligible('build',name))
        self.assertFalse(r.binary_eligible('control','unit.o'))

    def test_historical_document_uses_exact_archive_not_live_doc(self):
        raw=b'preserved historical document\n';doc=pin(r.DOC,len(raw));doc['sha256']=hashlib.sha256(raw).hexdigest()
        archive=pin(r.BACKUP/'INHERITED_DOCUMENT.md.gz',25)
        value=dict(document_pin=doc,archive_pin=archive,all_original_bytes_verified=True);seen=[]
        with patch.object(r,'verify',side_effect=lambda p,c:seen.append(p)),patch.object(r.gzip,'open',side_effect=lambda *a,**kw:io.BytesIO(raw)):
            r.validate_document_archive(value)
        self.assertEqual(seen,[archive,archive])
        with patch.object(r,'verify'),patch.object(r.gzip,'open',side_effect=lambda *a,**kw:io.BytesIO(raw+b'x')):
            with self.assertRaises(Refusal):r.validate_document_archive(value)

    def test_audit_source_text_snapshots_restore_exact_pinned_bytes(self):
        added={};snapshots={}
        for index,name in enumerate(r.AUDIT_NAMES):
            path=str(r.AUDIT_OFFLINE/name);text='retained source '+str(index)+'\n';raw=text.encode()
            row=pin(path,len(raw));row['sha256']=hashlib.sha256(raw).hexdigest()
            added[path]=row;snapshots[path]=text
        original={str(r.ROOT/'old'/str(i)):pin(r.ROOT/'old'/str(i)) for i in range(390)}
        combined=dict(original,**added)
        record=dict(source_pins=combined,source_count=392,source_closure_sha256=r.digest(combined),
            new_source_snapshots=snapshots,retained_count=946,new_count=21,count=967,source_pins_unchanged=True,
            declared=list(range(967)),executed=list(range(967)),build_qualified=False,compiler_started=False,
            execution_admitted=False,native_started=False,transport_started=False,
            errors=0,failures=0,skipped=0)
        r.validate_retained_audit_pure(record,combined,added)
        for kind in ('text','missing','pin-object','count','digest'):
            altered=deepcopy(record);name=next(iter(added))
            if kind=='text':altered['new_source_snapshots'][name]+='x'
            elif kind=='missing':del altered['new_source_snapshots'][name]
            elif kind=='pin-object':altered['new_source_snapshots'][name]=added[name]
            elif kind=='count':altered['count']-=1
            else:altered['source_closure_sha256']='b'*64
            with self.subTest(kind=kind),self.assertRaises(Refusal):r.validate_retained_audit_pure(altered,combined,added)


class AuthorizationAndNativeTests(unittest.TestCase):
    def authority(self):return p.authorization_template('continue',sources()[1])

    def test_import_time_counts_against_independent_worker_deadline(self):
        self.assertEqual(p.audit_alarm_seconds(100.,110.,115.,'before'),15.)
        self.assertEqual(p.audit_alarm_seconds(0.,285.,287.,'before'),3.)
        self.assertEqual(p.audit_alarm_seconds(0.,285.,287.,'after'),13.)
        for args in ((0.,10.,30.,'before'),(0.,285.,290.,'before'),(0.,285.,300.,'after')):
            with self.subTest(args=args),self.assertRaises(Refusal):p.audit_alarm_seconds(*args)

    def test_saved_resource_validation_reuses_same_supplied_basis(self):
        original,union=sources();basis={'unique_phase_basis':True};effective=r.execution_budget_from_usage(debt())
        budget=dict(elapsed_seconds=1.,worker_elapsed_seconds=1.,peak_rss_bytes=1024,wall_cap_seconds=300,
            work_cap_seconds=290,rss_cap_bytes=512*2**20,threads=1,worker_cap_seconds=20,finalization_only=False)
        ledger={'values':{'sample':1},'gates':{'sample':True}}
        value=dict(schema=p.RESOURCE_SCHEMA,status='MEASURED_COMPLETE_RESOURCES_READONLY',operation='build',phase='before',
            owner_started=1.,source_pins=union,ledger=ledger,execution_outside_usage=debt(),
            execution_envelopes=effective['execution_envelopes'],current_free_bytes=10,filesystem_free_bytes=10,
            current_open_unlinked_bytes=0,fd_observation={'bytes':0},
            forecast=dict(ledger['values'],gates=ledger['gates'],root_count=228),budget=budget)
        with patch.object(r,'validate_collected',return_value={}) as measured,patch.object(r,'frozen_basis',side_effect=AssertionError('reload')):
            p.validate_resources(value,operation='build',phase='before',owner_started=1.,source_pins=union,base=basis)
        self.assertIs(measured.call_args.args[1],basis)

    def test_concrete_authority_is_build_readonly_only(self):
        value=self.authority();self.assertEqual(value['approved_caps'],r.CAPS)
        self.assertEqual(len(value['source_pins']),405)
        self.assertFalse(value['transport_authorized']);self.assertFalse(value['initialization_authorized'])
        self.assertFalse(value['execution_admitted'])

    def test_old_quota_or_changed_identity_cannot_authorize_new_scope(self):
        for old in (661,684):
            value=self.authority();value['approved_caps']['source_bytes']=old*2**20
            with self.subTest(old=old),self.assertRaises(Refusal):p.validate_authorization(value)
        value=self.authority();value['source_pins'][next(iter(value['source_pins']))]['sha256']='b'*64
        with self.assertRaises(Refusal):p.validate_authorization(value)

    def test_time_memory_threads_and_no_transport_are_fixed(self):
        for key in ('host_seconds','rss_bytes','threads'):
            value=self.authority();value['limits'][key]+=1
            with self.subTest(key=key),self.assertRaises(Refusal):p.validate_authorization(value)
        for key in ('transport_authorized','initialization_authorized','execution_admitted','unknown'):
            value=self.authority();value[key]=True
            with self.subTest(key=key),self.assertRaises(Refusal):p.validate_authorization(value)

    def test_all_six_native_scenarios_are_bounded_and_parent_is_prior390(self):
        jobs=n.expected_jobs('/usr/bin/python');self.assertEqual(len(jobs),6)
        self.assertEqual(jobs[-1]['case'],'post-yield-indirect-exit')
        self.assertTrue(all(row['timeout_seconds']==20 and row['cwd']==str(n.R) for row in jobs))
        self.assertEqual(n.PARENT_PREPARATION,p.HERE.parent.parent/'PREPARATION_BUILD.json.gz')
        self.assertEqual(n.SOURCE_COUNT,405)

    def frontier(self):
        paths=n.paths('controlled-frontier-chain');steps=[];reaped=[]
        for i in range(2):
            steps.append(dict(born=dict(pin=pin(paths['born'+str(i)]),value=dict(index=i,pid=100+i))))
            reaped.append(dict(pin=pin(paths['reaped'+str(i)]),value=dict(index=i,raw_status=0)))
        return dict(frontier_driver=dict(steps=steps,reaped=reaped))

    def test_original_frontier_markers_and_reaps_reverified(self):
        command=self.frontier();rows={item['pin']['path']:item for item in
            [x['born'] for x in command['frontier_driver']['steps']]+command['frontier_driver']['reaped']};seen=[]
        def read(path,check):
            seen.append(str(path));row=rows[str(path)];return row['value'],row['pin']
        with patch.object(p,'read',side_effect=read):p.verify_actual_frontier_markers(command,n)
        self.assertEqual(set(seen),set(rows));self.assertEqual(len(seen),4)

    def test_missing_changed_or_redirected_frontier_raw_evidence_rejected(self):
        original=self.frontier();rows={item['pin']['path']:item for item in
            [x['born'] for x in original['frontier_driver']['steps']]+original['frontier_driver']['reaped']}
        def read(path,check):
            row=rows[str(path)];return row['value'],row['pin']
        for kind in ('missing','pin','value','path'):
            bad=deepcopy(original)
            if kind=='missing':bad['frontier_driver']['steps'].pop()
            elif kind=='pin':bad['frontier_driver']['reaped'][1]['pin']['sha256']='b'*64
            elif kind=='value':bad['frontier_driver']['steps'][0]['born']['value']['pid']+=1
            else:bad['frontier_driver']['reaped'][0]['pin']['path']='/wrong'
            with self.subTest(kind=kind),patch.object(p,'read',side_effect=read),self.assertRaises(Refusal):
                p.verify_actual_frontier_markers(bad,n)

    def pending_markers(self):
        files=n.paths('post-yield-indirect-exit');held=dict(pipe_eof=True,waitpid_called=False)
        raw=dict(pid=42,wait_pid=42,raw_status=0,returncode=0)
        release=pin(files['release_reap'],2);release['sha256']=hashlib.sha256(b'1\n').hexdigest()
        return dict(held=held,held_pin=pin(files['held']),pending_driver=dict(raw_wait=raw,
            raw_wait_pin=pin(files['reaped0']),release_pin=release))

    def test_original_pending_markers_and_helper_waits_are_reverified(self):
        command=self.pending_markers();files=n.paths('post-yield-indirect-exit');seen=[]
        rows={str(files['held']):(command['held'],command['held_pin']),
            str(files['reaped0']):(command['pending_driver']['raw_wait'],command['pending_driver']['raw_wait_pin'])}
        with patch.object(p,'read',side_effect=lambda name,check:rows[str(name)]),             patch.object(p,'verify',side_effect=lambda row,check:seen.append(row)),             patch.object(Path,'open',side_effect=lambda *a,**kw:io.BytesIO(b'1\n')):
            p.verify_actual_pending_markers(command,n)
        self.assertEqual(seen,[command['pending_driver']['release_pin']]*2)

    def test_pending_held_wait_release_drift_or_redirect_is_rejected(self):
        original=self.pending_markers();files=n.paths('post-yield-indirect-exit')
        rows={str(files['held']):(original['held'],original['held_pin']),
            str(files['reaped0']):(original['pending_driver']['raw_wait'],original['pending_driver']['raw_wait_pin'])}
        for kind in ('held','wait','held-path','wait-pin','release-path','release-size','release-sha','release-bytes'):
            value=deepcopy(original);proof=value['pending_driver']
            if kind=='held':value['held']['waitpid_called']=True
            elif kind=='wait':proof['raw_wait']['raw_status']=9
            elif kind=='held-path':value['held_pin']['path']='/wrong'
            elif kind=='wait-pin':proof['raw_wait_pin']['sha256']='b'*64
            elif kind=='release-path':proof['release_pin']['path']='/wrong'
            elif kind=='release-size':proof['release_pin']['size_bytes']=3
            elif kind=='release-sha':proof['release_pin']['sha256']='b'*64
            data=b'0\n' if kind=='release-bytes' else b'1\n'
            with self.subTest(kind=kind),patch.object(p,'read',side_effect=lambda name,check:rows[str(name)]),                 patch.object(p,'verify'),patch.object(Path,'open',side_effect=lambda *a,**kw:io.BytesIO(data)),                 self.assertRaises(Refusal):p.verify_actual_pending_markers(value,n)

if __name__=='__main__':unittest.main()
