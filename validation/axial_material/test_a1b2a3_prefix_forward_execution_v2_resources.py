"""Pure tests of conserved V2 envelopes, exact source unions and live usage."""
import copy
import os
from pathlib import Path
import tempfile
import types
import unittest
from unittest.mock import patch

import a1b2a3_prefix_forward_execution_v2_resources as m


def pin(path,size=7):return dict(path=str(path),size_bytes=size,sha256='a'*64,identity=[1,2,3,1,size,4,5])
def base():
    return dict(root_paths=[*['/private/tmp/v2-retained-'+str(i) for i in range(191)],str(m.previous.C),str(m.OUT)],
        values=dict(projected_fresh_bytes=5*2**30,projected_source_bytes=251*m.MIB,
            projected_history_bytes=40*2**30,projected_free_after_reserves_bytes=60*2**30,
            old_output_reserves_reused=False),execution_forecast=dict(gates=dict(control=True,output=True)),
        all_existing_reserves_retained=True,old_build_slots_reused=False,old_output_reserves_reused=False)
def forecast(b=None,**kwargs):
    args=dict(control_bytes=0,backup_bytes=0,output_bytes=36525640,implementation_bytes=0,phase='staged-inputs');args.update(kwargs)
    return m.forecast(base() if b is None else b,**args)
def sources():
    old={str(m.ROOT/('old-v2-fixture-'+str(i)+'.py')):pin(m.ROOT/('old-v2-fixture-'+str(i)+'.py')) for i in range(189)}
    return old,{**old,**{str(m.FOLDER/n):pin(m.FOLDER/n) for n in m.EXPECTED_NAMES}}
def live():
    f=forecast(control_bytes=100,backup_bytes=200)
    return dict(schema=m.SCHEMA,values=f['values'],proposed_caps=dict(m.CAPS),
        filesystem_free_bytes=70*2**30,baseline_open_unlinked_bytes=4888)


class EnvelopeTests(unittest.TestCase):
    def test_only_three_new_full_envelopes_added(self):
        b=base();f=forecast(b)
        for key,delta in zip(m.FIELDS,[3.5,3.5,3.5,-3.5]):
            self.assertEqual(f['values'][key]-b['values'][key],int(delta*m.MIB))
        self.assertTrue(all(f['gates'].values()));self.assertEqual(f['additional_cap_reserve_bytes'],0)
        self.assertEqual(f['additional_future_output_bytes'],0)
        self.assertEqual(f['values']['v2_added_control_reserve_bytes'],2*m.MIB)
        self.assertEqual(f['values']['v2_added_backup_reserve_bytes'],m.MIB)

    def test_actual_new_sources_consume_new_envelope_once(self):
        before=forecast();b=base();size=210123
        for key in m.FIELDS[:3]:b['values'][key]+=size
        b['values'][m.FIELDS[3]]-=size
        after=forecast(b,implementation_bytes=size)
        for key in m.FIELDS:self.assertEqual(after['values'][key],before['values'][key])
        self.assertEqual(after['values']['v2_implementation_actual_bytes']+
                         after['values']['v2_implementation_remaining_bytes'],m.EXTERNAL_SOURCE_BOUND)

    def test_backup_full_reserve_not_refunded_when_empty(self):
        empty=forecast();used=forecast(backup_bytes=m.BACKUP_BOUND-1)
        for key in m.FIELDS[:3]:self.assertEqual(empty['values'][key],used['values'][key])
        self.assertEqual(used['values'][m.FIELDS[3]]-empty['values'][m.FIELDS[3]],m.BACKUP_BOUND-1)
        self.assertTrue(empty['backup_full_reserve_retained'])

    def test_control_actual_releases_only_remaining_free_reserve(self):
        before=forecast();after=forecast(control_bytes=54321)
        for key in m.FIELDS[:3]:self.assertEqual(after['values'][key],before['values'][key])
        self.assertEqual(after['values'][m.FIELDS[3]]-before['values'][m.FIELDS[3]],54321)

    def test_no_duplicate_output_reserve_or_staging_charge(self):
        before=forecast(output_bytes=0,phase='before-output');after=forecast()
        for key in m.FIELDS:self.assertEqual(after['values'][key],before['values'][key])
        self.assertEqual(after['values']['new_output_full_bytes'],128*m.MIB)
        self.assertEqual(after['values']['execution_added_future_output_bytes'],0)

    def test_unchanged_caps_exact_and_no_new_cap_delta(self):
        for key in m.CAPS:
            for delta in (-1,1):
                caps=dict(m.CAPS);caps[key]+=delta
                with self.subTest(key=key,delta=delta),self.assertRaises(Exception):forecast(proposed_caps=caps)
        f=forecast();self.assertEqual(f['values']['v2_additional_source_cap_reserve_bytes'],0)
        self.assertEqual(f['values']['v2_additional_fresh_cap_reserve_bytes'],0)

    def test_boolean_cap_refused(self):
        caps=dict(m.CAPS);caps['fresh_bytes']=True
        with self.assertRaises(Exception):forecast(proposed_caps=caps)

    def test_old_roots_and_reserved_space_cannot_be_refunded(self):
        for key,value in (('all_existing_reserves_retained',False),('old_output_reserves_reused',True),('old_build_slots_reused',True)):
            b=base();b[key]=value
            with self.subTest(key=key),self.assertRaises(Exception):forecast(b)
        b=base();b['values']['old_output_reserves_reused']=True
        with self.assertRaises(Exception):forecast(b)

    def test_old_control_output_failures_survive(self):
        for gate in ('control','output'):
            b=base();b['execution_forecast']['gates'][gate]=False
            with self.subTest(gate=gate):self.assertFalse(forecast(b)['gates'][gate])

    def test_control_backup_output_source_strict_bounds(self):
        for key,bound in (('control_bytes',m.CONTROL_BOUND),('backup_bytes',m.BACKUP_BOUND),
                          ('output_bytes',m.OUTPUT_BOUND),('implementation_bytes',m.EXTERNAL_SOURCE_BOUND)):
            for value in (bound,-1,True):
                with self.subTest(key=key,value=value),self.assertRaises(Exception):forecast(**{key:value})

    def test_final_receipt_is_real_half_megabyte_partition(self):
        self.assertEqual(m.FINAL_RECEIPT_RESERVE_BYTES,512*1024)
        self.assertEqual(m.NORMAL_CONTROL_LIMIT_BYTES+m.FINAL_RECEIPT_RESERVE_BYTES,m.CONTROL_BOUND)
        self.assertEqual(m.CONTROL_BOUND,2*m.MIB)

    def test_no_new_authority_from_proposal(self):
        f=forecast()
        for key in ('proposed_caps_authorized','execution_admitted','transport_authorized'):
            self.assertIs(f[key],False)

    def test_exact_fresh_source_history_caps_refused(self):
        for key,gate,bound in ((m.FIELDS[0],'fresh',m.CAPS['fresh_bytes']),
            (m.FIELDS[1],'source',m.CAPS['source_bytes']),
            (m.FIELDS[2],'history',m.previous.prior.previous.proposal.HISTORY_BOUND)):
            b=base();b['values'][key]=bound-int(3.5*m.MIB)
            with self.subTest(gate=gate):self.assertFalse(forecast(b)['gates'][gate])

    def test_free_floor_inclusive_and_underflow_refused(self):
        b=base();b['values'][m.FIELDS[3]]=m.previous.prior.previous.proposal.FREE_FLOOR+int(3.5*m.MIB)
        self.assertTrue(forecast(b)['gates']['free']);b['values'][m.FIELDS[3]]-=1
        self.assertFalse(forecast(b)['gates']['free']);b['values'][m.FIELDS[3]]=0
        with self.assertRaises(Exception):forecast(b)

    def test_invalid_bytes_and_phase_refused(self):
        for key in m.FIELDS:
            b=base();b['values'][key]=False
            with self.subTest(key=key),self.assertRaises(Exception):forecast(b)
        with self.assertRaises(Exception):forecast(phase='unknown')
        with self.assertRaises(Exception):forecast(phase='before-output',output_bytes=1)

    def test_base_not_mutated(self):
        b=base();original=copy.deepcopy(b);forecast(b);self.assertEqual(b,original)


class ClosureTests(unittest.TestCase):
    def test_195_roots_and_no_duplicate_output_or_nested_context(self):
        b=base();result=m.roots(b['root_paths'])
        self.assertEqual(result,b['root_paths']+[str(m.C),str(m.BACKUP_ROOT)])
        self.assertEqual(result.count(str(m.OUT)),1);self.assertNotIn(str(m.CONTEXT),result)

    def test_missing_duplicate_new_reused_root_refused(self):
        for mode in ('missing','duplicate','new-control','new-backup','old-control','old-output'):
            paths=base()['root_paths']
            if mode=='missing':paths.pop()
            elif mode=='duplicate':paths[0]=paths[1]
            elif mode=='new-control':paths[0]=str(m.C)
            elif mode=='new-backup':paths[0]=str(m.BACKUP_ROOT)
            elif mode=='old-control':paths[-2]='/private/tmp/no-old-control'
            else:paths[-1]='/private/tmp/no-old-output'
            with self.subTest(mode=mode),self.assertRaises(Exception):m.roots(paths)

    def test_nested_and_noncanonical_roots_refused(self):
        for value in (str(m.C/'nested'),str(m.BACKUP_ROOT/'nested'),str(m.OUT.parent),
                      'relative','//private/tmp/x','/private/tmp/a/../b'):
            paths=base()['root_paths'];paths[0]=value
            with self.subTest(value=value),self.assertRaises(Exception):m.roots(paths)

    def test_exact_189_plus_eight_sources(self):
        old,full=sources();self.assertEqual(m.validate_sources(full,old),56)
        self.assertEqual(len(full),197)

    def test_old_identity_and_new_manifest_changes_refused(self):
        for mode in ('old','missing','extra','path'):
            old,full=sources();full=copy.deepcopy(full);name=str(m.FOLDER/m.EXPECTED_NAMES[0])
            if mode=='old':full[next(iter(old))]['identity'][1]+=1
            elif mode=='missing':full.pop(name)
            elif mode=='extra':full['/new.py']=pin('/new.py')
            else:full[name]['path']='/different.py'
            with self.subTest(mode=mode),self.assertRaises(Exception):m.validate_sources(full,old)

    def test_total_source_envelope_checked(self):
        old,full=sources()
        for name in m.EXPECTED_NAMES:full[str(m.FOLDER/name)]['size_bytes']=m.EXTERNAL_SOURCE_BOUND//8
        with self.assertRaises(Exception):m.validate_sources(full,old)

    def test_current_sources_has_complete_dynamic_union(self):
        old,full=sources();paths=[m.FOLDER/name for name in m.EXPECTED_NAMES]
        with patch.object(m,'frozen_basis',return_value=dict(sources=old)), \
             patch.object(m,'required_sources',return_value=paths), \
             patch.object(m,'pin',side_effect=lambda p,c:full[str(p)]), \
             patch.object(m.previous.prior.previous.execution,'validate_dynamic_sources') as dynamic:
            self.assertEqual(m.current_sources(),full);dynamic.assert_called_once_with(full)

    def test_unknown_import_cannot_be_hidden(self):
        module=types.SimpleNamespace(__file__=str(m.ROOT/'unknown_v2_import.py'))
        with patch.dict(m.previous.prior.previous.execution.sys.modules,{'unknown_v2_import':module}):
            with self.assertRaises(Exception):m.previous.prior.previous.execution.validate_dynamic_sources({})
            self.assertEqual(module.__file__,str(m.ROOT/'unknown_v2_import.py'))

    def test_old_control_manifest_requires_count_size_and_identity(self):
        rows={str(m.previous.C/('file-'+str(i))):pin(m.previous.C/('file-'+str(i)),0) for i in range(34)}
        rows[next(iter(rows))]['size_bytes']=3826593
        with patch.object(m,'OLD_CONTROL_SHA',m.digest(rows)),patch.object(m.previous,'control_inventory',return_value=rows):
            self.assertEqual(m.old_control_inventory(),rows)
            rows[next(iter(rows))]['identity'][1]+=1
            with self.assertRaises(Exception):m.old_control_inventory()

    def test_197_union_forwarded_without_frozen_189_collector(self):
        old,full=sources()
        for name in m.previous.NEW_SOURCE_NAMES:full.setdefault(str(m.ROOT/name),pin(m.ROOT/name))
        lower={'root_paths':['/private/tmp/low-v2-'+str(i) for i in range(190)]+[str(m.previous.prior.C),str(m.OUT)]}
        rows={'fixture':pin('/fixture')};projected={'values':{'fixture':'retained'}}
        with patch.object(m.previous,'retained_ledger',return_value=lower) as lower_collect, \
             patch.object(m,'old_control_inventory',return_value=rows), \
             patch.object(m.previous,'forecast',return_value=projected), \
             patch.object(m.previous,'collect_evidence',side_effect=AssertionError('frozen wrapper must not execute')):
            result=m.retained_ledger(full,123,lambda:None)
            self.assertEqual(lower_collect.call_args.args[0],full)
            self.assertEqual(result['source_pins'],full);self.assertEqual(len(result['root_paths']),193)


class LiveTests(unittest.TestCase):
    def args(self,full,**updates):
        result=dict(output_bytes=36525640,control_bytes=100,backup_bytes=200,
            filesystem_free_bytes=full['filesystem_free_bytes'],open_unlinked_bytes=4888,log_bytes=0)
        result.update(updates);return result

    def test_all_role_growth_consumes_existing_free_reserves_once(self):
        full=live();row=m.light_usage(full,**self.args(full,output_bytes=36525650,control_bytes=120,backup_bytes=230,
                filesystem_free_bytes=full['filesystem_free_bytes']-60))
        for key in m.FIELDS:self.assertEqual(row['values'][key],full['values'][key])
        self.assertEqual(row['backup_growth_since_full_bytes'],30)
        self.assertFalse(row['historical_roots_rescanned'])

    def test_unlinked_fd_baseline_remains_charged(self):
        full=live()
        for count in (4888,9000):
            row=m.light_usage(full,**self.args(full,open_unlinked_bytes=count))
            self.assertEqual(row['values'][m.FIELDS[0]]-full['values'][m.FIELDS[0]],count-4888)

    def test_each_role_and_log_live_cap(self):
        full=live()
        for key,value,gate in (('control_bytes',m.CONTROL_BOUND,'control'),('backup_bytes',m.BACKUP_BOUND,'control'),
                              ('output_bytes',m.OUTPUT_BOUND,'output'),('log_bytes',m.LOG_BOUND,'log')):
            with self.subTest(key=key):self.assertFalse(m.light_usage(full,**self.args(full,**{key:value}))['gates'][gate])

    def test_unobserved_backup_argument_is_actually_scanned(self):
        full=live();args=self.args(full);args.pop('backup_bytes')
        with patch.object(m,'tree_bytes',return_value=250) as scan:
            result=m.light_usage(full,**args);scan.assert_called_once_with(m.BACKUP_ROOT)
            self.assertEqual(result['backup_growth_since_full_bytes'],50)

    def test_all_live_measurements_reject_negative_and_boolean(self):
        full=live()
        for key in self.args(full):
            for value in (-1,True):
                with self.subTest(key=key,value=value),self.assertRaises(Exception):m.light_usage(full,**self.args(full,**{key:value}))

    def test_bad_schema_rejected(self):
        full=live();full['schema']='old'
        with self.assertRaises(Exception):m.light_usage(full,**self.args(full))

    def test_policy_preserves_full_old_and_new_reservations(self):
        p=m.policy(m.CAPS)
        self.assertEqual((p['charged_root_count'],p['inherited_root_count']),(195,193))
        self.assertEqual(p['old_control_full_reserve_bytes'],4*m.MIB)
        self.assertEqual(p['backup_reserve_bytes'],m.MIB)
        self.assertEqual(p['final_receipt_reserve_bytes'],m.MIB//2)
        self.assertEqual(p['execution_added_output_reserve_bytes'],0)
        self.assertFalse(p['old_source_envelope_reused']);self.assertFalse(p['resource_authorization_checked'])


class BackupFilesystemTests(unittest.TestCase):
    def test_absent_and_complete_tree_bytes(self):
        with tempfile.TemporaryDirectory(dir='/private/tmp') as folder:
            root=Path(folder)/'backup';self.assertEqual(m.tree_bytes(root),0)
            root.mkdir();(root/'part').mkdir();(root/'one').write_bytes(b'12');(root/'part/two').write_bytes(b'345')
            self.assertEqual(m.tree_bytes(root),5)

    def test_symlink_hardlink_fifo_refused(self):
        for mode in ('symlink','hardlink','fifo'):
            with self.subTest(mode=mode),tempfile.TemporaryDirectory(dir='/private/tmp') as folder:
                root=Path(folder);(root/'raw').write_bytes(b'1')
                if mode=='symlink':(root/'other').symlink_to(root/'raw')
                elif mode=='hardlink':os.link(root/'raw',root/'other')
                else:os.mkfifo(root/'other')
                with self.assertRaises(Exception):m.tree_bytes(root)

    def test_backup_inventory_has_independent_hard_cap(self):
        with tempfile.TemporaryDirectory(dir='/private/tmp') as folder:
            root=Path(folder);(root/'artifact').write_bytes(b'123')
            with patch.object(m,'BACKUP_ROOT',root),patch.object(m,'BACKUP_BOUND',3):
                with self.assertRaises(Exception):m.backup_inventory()


if __name__=='__main__':unittest.main()
