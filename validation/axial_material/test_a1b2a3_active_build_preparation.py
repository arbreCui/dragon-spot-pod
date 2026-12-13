"""Pure tests for conserved roots, accounting, identities and build-only admission."""
import copy
import os
from pathlib import Path
import tempfile
import types
import unittest
from unittest.mock import patch
import a1b2a3_active_build_preparation as m


def fp(path,size=7):
    return dict(path=str(path),size_bytes=size,sha256='a'*64,identity=[1,2,3,1,size,4,5])


def sources():
    frozen={str(m.ROOT/('fixture_active_old_%03d.py'%i)):fp(m.ROOT/('fixture_active_old_%03d.py'%i))
            for i in range(204)}
    return frozen,dict(frozen,**{str(m.ROOT/n):fp(m.ROOT/n) for n in m.NEW_SOURCE_NAMES})


def baseline():
    old=dict(projected_fresh_bytes=6335070426,projected_source_bytes=267910794,
        projected_history_bytes=51393700000,projected_free_after_reserves_bytes=89*2**30,
        future_output_bytes=40*m.MIB,admission_control_current_bytes=m.MIB,
        preserved_old_reserve=128*m.MIB)
    report=dict(values=old,filesystem_free_bytes=100*2**30,baseline_open_unlinked_bytes=200)
    return dict(root_paths=['/private/tmp/retained-active-%03d'%i for i in range(195)],
        baseline=dict(full_report=report),values=old,
        current_free_bytes=report['filesystem_free_bytes'],current_open_unlinked_bytes=200,
        all_existing_reserves_retained=True,old_output_reserves_reused=False,old_build_slots_reused=False)


class AccountingTests(unittest.TestCase):
    def test_five_resource_four_execution_roles(self):
        self.assertEqual(set(m.RESOURCE_PATHS),{'export','build','candidate','control','backup'})
        self.assertEqual(set(m.PATHS),set(m.RESOURCE_PATHS)-{'backup'})
        self.assertEqual(set(m.SOURCE_ENVELOPES),set(m.PATHS))
        self.assertEqual(m.CAPS,dict(fresh_bytes=53*2**27,source_bytes=336*m.MIB))
        self.assertEqual(m.LIMITS,m.frozen.LIMITS)

    def test_complete_arithmetic_retains_every_reserve(self):
        b=baseline();original=copy.deepcopy(b)
        got=m.project_budget(b,m.zero_usage(),0)
        for key,n in zip(m.proposal.FIELDS,(730,76,1370,-1370)):
            self.assertEqual(got[key]-b['values'][key],n*m.MIB+(512*1024 if n>0 else -512*1024))
        self.assertEqual(got['preserved_old_reserve'],128*m.MIB)
        self.assertEqual(got['root_count'],200)
        self.assertEqual(got['implementation_full_reserve_bytes'],m.MIB)
        self.assertEqual(got['inherited_offline_pool_bytes'],480*1024)
        self.assertEqual(got['inherited_draft_pool_bytes'],32*1024)
        self.assertEqual(b,original)
        self.assertTrue(all(got['gates'].values()))

    def test_actual_new_files_credit_free_only_once(self):
        b=baseline();zero=m.project_budget(b,m.zero_usage(),0)
        usage=m.zero_usage();usage['backup']=dict(bytes=1000,source_bytes=1000,files=1)
        usage['control']=dict(bytes=1500,source_bytes=1500,files=1)
        b['current_free_bytes']-=2600
        got=m.project_budget(b,usage,100)
        self.assertEqual(got['projected_free_after_reserves_bytes'],zero['projected_free_after_reserves_bytes'])
        for k in m.proposal.FIELDS[:3]:self.assertEqual(got[k],zero[k])
        self.assertEqual(got['directory_actual_bytes'],2500)
        self.assertEqual(got['implementation_remaining_bytes'],m.MIB-100)

    def test_own_unlinked_delta_in_fresh_budget(self):
        b=baseline();a=m.project_budget(b,m.zero_usage(),0);b['current_open_unlinked_bytes']+=1234
        z=m.project_budget(b,m.zero_usage(),0)
        self.assertEqual(z['projected_fresh_bytes']-a['projected_fresh_bytes'],1234)
        self.assertEqual(z['projected_source_bytes'],a['projected_source_bytes'])

    def test_backup_cannot_hide_as_binary(self):
        usage=m.zero_usage();usage['backup']=dict(bytes=4*m.MIB+1,source_bytes=0,files=1)
        with self.assertRaises(Exception):m.validate_usage(usage)
        usage['backup']=dict(bytes=17,source_bytes=18,files=1)
        with self.assertRaises(Exception):m.validate_usage(usage)

    def test_missing_role_or_extra_fields_refused(self):
        bad=m.zero_usage();del bad['backup']
        with self.assertRaises(Exception):m.validate_usage(bad)
        bad=m.zero_usage();bad['control']['unknown']=1
        with self.assertRaises(Exception):m.validate_usage(bad)

    def test_implementation_cap_and_old_reserve_flags(self):
        with self.assertRaises(Exception):m.project_budget(baseline(),m.zero_usage(),m.MIB)
        for key,value in (('all_existing_reserves_retained',False),('old_output_reserves_reused',True),
                          ('old_build_slots_reused',True)):
            b=baseline();b[key]=value
            with self.subTest(key=key),self.assertRaises(Exception):m.project_budget(b,m.zero_usage(),0)

    def test_resource_gates_fail_without_changing_caps(self):
        b=baseline();b['values']['projected_source_bytes']=m.CAPS['source_bytes']
        got=m.project_budget(b,m.zero_usage(),0)
        self.assertFalse(got['gates']['source'])

    def test_exact_root_count_and_disjointness(self):
        roots=baseline()['root_paths'];self.assertEqual(len(m.complete_roots(roots)),200)
        for bad in (roots[:-1],roots+[roots[0]],roots[:-1]+[str(m.C)]):
            with self.assertRaises(Exception):m.complete_roots(bad)
        bad=roots[:-1]+[str(m.C.parent)]
        with self.assertRaises(Exception):m.complete_roots(bad)

    def test_canonical_roots_only(self):
        roots=baseline()['root_paths']
        for name in ('relative','//tmp/alias','/private/tmp/a/../b',123):
            with self.subTest(name=name),self.assertRaises(Exception):m.complete_roots(roots[:-1]+[name])


class SourceTests(unittest.TestCase):
    def test_exact_204_plus_eight_source_union(self):
        old,new=sources();self.assertEqual(len(new),212)
        self.assertEqual(m.validate_source_closure(new,old),56)
        self.assertEqual(len(m.NEW_SOURCE_NAMES),8)

    def test_source_loss_extra_or_drift_refused(self):
        old,new=sources();path=next(iter(old))
        for action in ('missing','extra','drift','wrong_path'):
            bad=copy.deepcopy(new)
            if action=='missing':del bad[path]
            elif action=='extra':bad['/extra']=fp('/extra')
            elif action=='drift':bad[path]['sha256']='b'*64
            else:bad[path]['path']='/different'
            with self.subTest(action=action),self.assertRaises(Exception):m.validate_source_closure(bad,old)

    def test_new_source_size_and_boolean_refused(self):
        old,new=sources();key=str(m.ROOT/m.NEW_SOURCE_NAMES[0])
        for value in (m.MIB,True,-1):
            bad=copy.deepcopy(new);bad[key]['size_bytes']=value
            with self.assertRaises(Exception):m.validate_source_closure(bad,old)

    def test_dynamic_import_is_not_hidden(self):
        pins={str(Path(v.__file__).absolute()):{} for v in tuple(m.sys.modules.values())
              if getattr(v,'__file__',None) and Path(v.__file__).absolute().is_relative_to(m.ROOT)}
        path=m.ROOT/'undeclared_active_fixture.py'
        with patch.dict(m.sys.modules,{'undeclared_active_fixture':types.SimpleNamespace(__file__=str(path))}):
            with self.assertRaisesRegex(Exception,'undeclared dynamic'):m.execution.validate_dynamic_sources(pins)

    def test_non_project_stdlib_import_does_not_expand_closure(self):
        pins={str(Path(v.__file__).absolute()):{} for v in tuple(m.sys.modules.values())
              if getattr(v,'__file__',None) and Path(v.__file__).absolute().is_relative_to(m.ROOT)}
        m.execution.validate_dynamic_sources(pins)


class SnapshotTests(unittest.TestCase):
    def scan(self,path):
        with patch.object(m,'complete_roots',return_value=[str(path)]):
            return m.scan_retained_roots([str(path)])

    def test_full_metadata_snapshot_changes_on_mutation(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=root/'input';p.write_bytes(b'ab')
            a=self.scan(root);p.write_bytes(b'cd');b=self.scan(root)
            self.assertEqual(a[str(root)]['bytes'],b[str(root)]['bytes'])
            self.assertNotEqual(a[str(root)]['metadata_sha256'],b[str(root)]['metadata_sha256'])

    def test_add_remove_and_absent_root_visible(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'owned';self.assertEqual(self.scan(root)[str(root)],dict(state='ABSENT'))
            root.mkdir();a=self.scan(root);(root/'new').write_bytes(b'x');b=self.scan(root)
            self.assertEqual(a[str(root)]['files'],0);self.assertEqual(b[str(root)]['files'],1)
            self.assertNotEqual(a,b)

    def test_retained_alias_recorded_without_duplicate_payload(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);target=root/'input';target.write_bytes(b'ab');link=root/'alias';link.symlink_to('input')
            got=self.scan(root)[str(root)]
            self.assertEqual((got['files'],got['bytes']),(1,2))
            row=got['symlinks']['alias']
            self.assertEqual(row['readlink'],'input')
            self.assertEqual(row['target_path'],str(target))
            self.assertEqual(row['link_identity'],list(m.old.previous.identity._identity(link.lstat())))
            self.assertEqual(row['target_identity'],list(m.old.previous.identity._identity(target.lstat())))

    def test_retained_redirect_and_target_change_visible(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);one=root/'one';two=root/'two';one.write_bytes(b'a');two.write_bytes(b'b')
            link=root/'alias';link.symlink_to('one');a=self.scan(root)
            link.unlink();link.symlink_to('two');b=self.scan(root)
            self.assertNotEqual(a,b)
            two.write_bytes(b'c');c=self.scan(root)
            self.assertNotEqual(b[str(root)]['symlinks'],c[str(root)]['symlinks'])
            self.assertEqual(b[str(root)]['bytes'],c[str(root)]['bytes'])

    def test_retained_missing_escape_directory_and_cycle_refused(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d);root=base/'root';root.mkdir();outside=base/'outside';outside.write_bytes(b'x')
            link=root/'alias'
            for target in ('missing','../outside','.','alias'):
                with self.subTest(target=target):
                    link.symlink_to(target)
                    with self.assertRaises(Exception):self.scan(root)
                    link.unlink()

    def test_retained_hardlink_still_refused(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=root/'input';p.write_bytes(b'x');os.link(p,root/'alias')
            with self.assertRaises(Exception):self.scan(root)

    def test_new_roles_still_refuse_existing_alias(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);paths={k:str(root/k) for k in m.RESOURCE_PATHS}
            for name in paths.values():Path(name).mkdir()
            target=Path(paths['backup'])/'input';target.write_bytes(b'x')
            for role in paths:
                link=Path(paths[role])/'alias';link.symlink_to(target)
                with patch.object(m,'RESOURCE_PATHS',paths),self.subTest(role=role),self.assertRaises(Exception):
                    m.scan_roles()
                link.unlink()

    def test_every_entry_invokes_shared_budget(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'a').write_text('a');calls=[]
            with patch.object(m,'complete_roots',return_value=[str(root)]):
                m.scan_retained_roots([str(root)],lambda:calls.append(1))
            self.assertGreaterEqual(len(calls),2)


class AuthorizationTests(unittest.TestCase):
    def test_exact_authorization_template_is_build_only(self):
        auth=m.authorization_template('This round 6.625 GiB/336 MiB, complete build and read-only admission, no transport started')
        self.assertEqual(auth['resource_caps'],m.CAPS)
        self.assertEqual(auth['resource_paths'],m.RESOURCE_PATHS)
        self.assertEqual(auth['paths'],m.PATHS)
        self.assertFalse(auth['transport_authorized'])
        self.assertEqual(auth['allowed_operations'],m.ALLOWED_OPERATIONS)

    def test_authorization_fields_cannot_expand_or_reduce(self):
        auth=m.authorization_template('approved')
        for key,value in (('transport_authorized',True),('user_statement',''),
                          ('allowed_operations',['transport']),('resource_caps',m.proposal.REFERENCE)):
            bad=copy.deepcopy(auth);bad[key]=value
            with self.subTest(key=key),self.assertRaises(Exception):m.validate_authorization(bad)
        bad=dict(auth,unrequested=True)
        with self.assertRaises(Exception):m.validate_authorization(bad)

    def test_same_host_identity_required(self):
        auth=m.authorization_template('approved');auth['environment']['uid']+=1
        with self.assertRaises(Exception):m.validate_authorization(auth)

    def test_no_process_or_signal_event_allowed(self):
        for event in ('subprocess.Popen','os.system','os.fork','os.forkpty','os.posix_spawn',
                      'os.posix_spawnp','os.exec','os.kill','os.killpg','pty.spawn'):
            with self.subTest(event=event),self.assertRaises(Exception):m.no_process(event,())
        m.no_process('open',())

    def test_original_clock_and_finalization_margin(self):
        with patch.object(m.time,'monotonic',return_value=291):
            with self.assertRaises(Exception):m.owner_clock(0)
            self.assertEqual(m.owner_clock(0,finalization_only=True),0)
        with patch.object(m.time,'monotonic',return_value=300):
            with self.assertRaises(Exception):m.owner_clock(0,finalization_only=True)

    def test_child_deadline_and_memory_limit(self):
        with patch.object(m.time,'monotonic',return_value=100),patch.object(m,'STARTED',90):b=m.Budget(0,worker=True)
        with patch.object(m.time,'monotonic',return_value=110):
            with self.assertRaises(Exception):b.check()
        with patch.object(m.time,'monotonic',return_value=100),patch.object(m,'STARTED',95),\
             patch.object(m.resource,'getrusage',return_value=types.SimpleNamespace(ru_maxrss=512*m.MIB)):
            with self.assertRaises(Exception):b.check()


class BackupTests(unittest.TestCase):
    def fixture(self):
        old,src=sources();expected={str(m.ROOT/n):src[str(m.ROOT/n)] for n in m.NEW_SOURCE_NAMES}
        value=dict(schema='SPOT_ACTIVE_BUILD_IMPLEMENTATION_RETENTION_V1',
            status='PASS_ALL_ORIGINAL_BYTES_RESTORED',source_pins=expected,
            restore=dict(all_original_bytes_verified=True,files=8),archive_pin=fp(m.BACKUP/'sources.tar.xz'))
        return src,value

    def test_exact_eight_source_backup(self):
        src,value=self.fixture();rp=fp(m.BACKUP/'IMPLEMENTATION_RETENTION_02.json.gz')
        with patch.object(m,'read',return_value=(value,rp)),patch.object(m,'verify') as verify:
            got=m.implementation_backup(src);verify.assert_called_once_with(value['archive_pin'],unittest.mock.ANY)
        self.assertEqual(got['source_pins'],value['source_pins'])

    def test_backup_must_restore_current_originals(self):
        src,value=self.fixture()
        for action in ('count','restore','source','scope'):
            bad=copy.deepcopy(value)
            if action=='count':bad['restore']['files']=7
            elif action=='restore':bad['restore']['all_original_bytes_verified']=False
            elif action=='source':bad['source_pins'][next(iter(bad['source_pins']))]['sha256']='b'*64
            else:bad['archive_pin']['path']='/private/tmp/not-owned.tar.xz'
            with patch.object(m,'read',return_value=(bad,fp('receipt'))),self.assertRaises(Exception):m.implementation_backup(src)

    def test_pending_archive_and_retention_identities_both_required(self):
        with patch.object(m,'read',return_value=({},dict(fp('receipt'),sha256=m.PENDING_SHA))),\
             patch.object(m,'pin',return_value=dict(fp('archive'),sha256=m.PENDING_ARCHIVE_SHA)):
            self.assertIn('archive_pin',m.pending_backup())
        with patch.object(m,'read',return_value=({},fp('receipt'))),self.assertRaises(Exception):m.pending_backup()


if __name__=='__main__':unittest.main()
