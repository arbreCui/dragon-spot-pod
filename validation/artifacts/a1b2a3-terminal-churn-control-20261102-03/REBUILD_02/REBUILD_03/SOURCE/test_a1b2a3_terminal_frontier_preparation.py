"""Memory-only checks for the nested rebuild budget and immutable evidence roles."""
from copy import deepcopy
import hashlib
import io
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import a1b2a3_terminal_frontier_resources as r
import a1b2a3_terminal_frontier_preparation as p
import process_frontier_native_validation as n
from a1b2a3_identity_recertification import Refusal


def pin(path,size=1):
    return dict(path=str(path),size_bytes=size,sha256='a'*64,identity=[1,2,33188,1,size,3,3])


def sources():
    original={str(r.ROOT/'synthetic'/('old-'+str(i)+'.py')):pin(r.ROOT/'synthetic'/('old-'+str(i)+'.py')) for i in range(366)}
    return original,dict(deepcopy(original),**{name:pin(name,2) for name in r.new_source_paths()})


def clean():
    return dict(forecast=dict(values=dict(r.FIXED_VALUES,projected_free_after_reserves_bytes=40*2**30),
        gates=dict.fromkeys(('fresh','source','history','free','output','control','log'),True)),
        fd_observation=dict(bytes=0),filesystem_free_bytes=80*2**30)


def debt():
    return dict(build=dict(bytes=38366627,source_bytes=29566611,files=3620),
        control=dict(bytes=10560105,source_bytes=10560105,files=192),
        backup=dict(bytes=3924079,source_bytes=3924079,files=21))


def outside():
    rows={}
    for role in r.CHILD_PATHS:
        root=r.ACCOUNTING_PATHS[role]
        rows[role]=dict(root=root,mutable_children=[r.MUTABLE_RELATIVE],append_only=False,
            files={'REBUILD_02/old.txt':pin(Path(root)/'REBUILD_02/old.txt',31)},
            directories={'.':[1,2,16877,501,20],'REBUILD_02':[1,3,16832,501,20]},
            children=['REBUILD_02'])
    return rows


class BudgetAndScopeTests(unittest.TestCase):
    def forecast(self,**kw):
        return r.forecast(clean(),current_free=kw.get('free',80*2**30),
            materialized_delta=kw.get('materialized',0),open_unlinked_bytes=kw.get('fd',0))

    def test_full_reserves_include_source_cap_delta_once(self):
        value=self.forecast();v=value['values']
        self.assertEqual(v['projected_fresh_bytes'],10272997594)
        self.assertEqual(v['projected_source_bytes'],692059786)
        self.assertEqual(v['projected_history_bytes'],59218780929)
        self.assertEqual(v['projected_free_after_reserves_bytes'],40*2**30-26*2**20)
        self.assertEqual(value['added_physical_bytes'],5*2**20)
        self.assertEqual(value['added_source_bytes'],21*2**20)
        self.assertEqual(value['source_cap_delta_bytes'],21*2**20)
        self.assertEqual(value['added_history_bytes'],26*2**20)
        self.assertEqual(value['fresh_cap_delta_bytes'],0)
        self.assertEqual(value['added_output_reserve_bytes'],0)
        self.assertEqual(value['added_native_reserve_bytes'],0)
        self.assertEqual(value['root_count'],228)
        self.assertEqual(r.CAPS,dict(fresh_bytes=10334765056,source_bytes=693108736))
        self.assertEqual(r.CAPS['fresh_bytes']-v['projected_fresh_bytes'],61767462)
        self.assertEqual(r.CAPS['source_bytes']-v['projected_source_bytes'],1048950)

    def test_initial_materialization_changes_only_free_not_fresh_or_source(self):
        self.assertEqual(self.forecast()['values'],self.forecast(free=80*2**30-12345,materialized=12345)['values'])

    def test_unknown_unlinked_bytes_are_counted(self):
        self.assertEqual(self.forecast(fd=8192)['values']['projected_fresh_bytes'],10272997594+8192)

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
            self.assertEqual(Path(r.PATHS[role]).relative_to(r.ACCOUNTING_PATHS[role]),Path('REBUILD_02/REBUILD_03'))
        self.assertEqual(r.BACKUP.relative_to(r.ACCOUNTING_PATHS['backup']),Path('REBUILD_02/REBUILD_03'))
        self.assertEqual(r.NEW_RESOURCE_PATHS,{})
        self.assertEqual(r.FINAL_RECEIPT_RESERVE_BYTES,256*1024)

    def test_child_budget_keeps_all_failed_source_copies(self):
        value=r.execution_budget_from_usage(debt())
        self.assertEqual(value['execution_envelopes']['build'],498504285)
        self.assertEqual(value['source_envelopes']['build'],20765037)
        self.assertEqual(value['execution_envelopes']['control'],6217111)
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
        value=debt();value['build']['source_bytes']=48*2**20;cases.append(value)
        for value in cases:
            with self.subTest(value=value),self.assertRaises((Refusal,ValueError)):r.execution_budget_from_usage(value)

    def test_complete_parent_caps_match_native_worker_and_supervisor(self):
        import prefix_forward_terminal_frontier_supervisor as s
        self.assertEqual(s.MONITOR_ENVELOPES,r.PHYSICAL)
        self.assertEqual(s.MONITOR_SOURCE_ENVELOPES,r.SOURCE)
        self.assertEqual(p.PHYSICAL_ALL,r.PHYSICAL)
        self.assertEqual(p.SOURCE_ALL,r.SOURCE)
        self.assertEqual(n.CAPS,r.CAPS)


class SourceAndBoundaryTests(unittest.TestCase):
    def test_frozen366_plus_exact_new10(self):
        original,union=sources()
        self.assertEqual(len(r.validate_source_union(original,union,modules=[])),376)
        self.assertEqual(len(r.NEW_SOURCE_NAMES),10)
        union[next(iter(original))]['sha256']='b'*64
        with self.assertRaises(Refusal):r.validate_source_union(original,union,modules=[])

    def test_mixed_fortran_source_preserved(self):
        original,union=sources();oldname=next(iter(original));row=original.pop(oldname);union.pop(oldname)
        name=oldname[:-3]+'.f';row['path']=name;original[name]=row;union[name]=deepcopy(row)
        self.assertEqual(len(r.validate_source_union(original,union,modules=[])),376)

    def test_undeclared_import_missing_and_overlarge_source_rejected(self):
        original,union=sources()
        with self.assertRaises(Refusal):r.validate_source_union(original,union,modules=[SimpleNamespace(__file__=str(r.ROOT/'unlisted.py'))])
        name=next(iter(r.new_source_paths()));union[name]['size_bytes']=r.IMPLEMENTATION_BOUND
        with self.assertRaises(Refusal):r.validate_source_union(original,union,modules=[])
        del union[name]
        with self.assertRaises(Refusal):r.validate_source_union(original,union,modules=[])

    def test_only_deep_child_is_mutable(self):
        rows=outside();r.validate_snapshots_shape(rows)
        r.validate_outside_shape(rows,{})
        for bad in ('REBUILD_02','REBUILD_02/REBUILD_03','REBUILD_02/REBUILD_03/leak','../escape'):
            altered=deepcopy(rows)
            if bad=='REBUILD_02':altered['build']['mutable_children']=[bad]
            else:altered['build']['files'][bad]=pin(Path(r.ACCOUNTING_PATHS['build'])/bad)
            with self.subTest(bad=bad),self.assertRaises(Refusal):r.validate_snapshots_shape(altered)

    def test_only_two_ancestors_have_stable_directory_identity(self):
        rows=outside();rows['build']['directories']['REBUILD_02/finished']=[1,4,16877,2,2,3,3]
        r.validate_snapshots_shape(rows)
        for name in ('.','REBUILD_02','REBUILD_02/finished'):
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

    def test_runtime_credit_is_exact_three_prefixes(self):
        io_module=r.old.old.old.historical.historical.old.previous
        runtime=next(iter(io_module.frozen.RUNTIME_NAMES))
        for prefix in ('','REBUILD_02/','REBUILD_02/REBUILD_03/'):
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


class AuthorizationAndNativeTests(unittest.TestCase):
    def authority(self):return p.authorization_template('continue',sources()[1])

    def test_concrete_authority_is_build_readonly_only(self):
        value=self.authority();self.assertEqual(value['approved_caps'],r.CAPS)
        self.assertEqual(len(value['source_pins']),376)
        self.assertFalse(value['transport_authorized']);self.assertFalse(value['initialization_authorized'])
        self.assertFalse(value['execution_admitted'])

    def test_old_quota_or_changed_identity_cannot_authorize_new_scope(self):
        value=self.authority();value['approved_caps']['source_bytes']=640*2**20
        with self.assertRaises(Refusal):p.validate_authorization(value)
        value=self.authority();value['source_pins'][next(iter(value['source_pins']))]['sha256']='b'*64
        with self.assertRaises(Refusal):p.validate_authorization(value)

    def test_time_memory_threads_and_no_transport_are_fixed(self):
        for key in ('host_seconds','rss_bytes','threads'):
            value=self.authority();value['limits'][key]+=1
            with self.subTest(key=key),self.assertRaises(Refusal):p.validate_authorization(value)
        for key in ('transport_authorized','initialization_authorized','execution_admitted','unknown'):
            value=self.authority();value[key]=True
            with self.subTest(key=key),self.assertRaises(Refusal):p.validate_authorization(value)

    def test_all_five_native_scenarios_are_bounded_and_parent_is_prior362(self):
        jobs=n.expected_jobs('/usr/bin/python');self.assertEqual(len(jobs),5)
        self.assertEqual(jobs[-1]['case'],'controlled-frontier-chain')
        self.assertTrue(all(row['timeout_seconds']==20 and row['cwd']==str(n.R) for row in jobs))
        self.assertEqual(n.PARENT_PREPARATION,p.HERE.parent.parent/'PREPARATION_BUILD.json.gz')
        self.assertEqual(n.SOURCE_COUNT,376)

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

if __name__=='__main__':unittest.main()
