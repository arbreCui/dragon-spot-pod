"""Pure reserve, closure and filesystem-boundary tests; no transport or compiler."""
import copy
import os
from pathlib import Path
import tempfile
import types
import unittest
from unittest.mock import patch

import a1b2a3_prefix_forward_plan_resources as m


def fake_pin(path,size=7):
    return dict(path=str(path),size_bytes=size,sha256='a'*64,identity=[1,2,3,1,size,4,5])


def base():
    return dict(root_paths=['/private/tmp/forward-retained-'+str(i) for i in range(190)],
        values=dict(projected_fresh_bytes=5*2**30,projected_source_bytes=240*m.MIB,
            projected_history_bytes=40*2**30,projected_free_after_reserves_bytes=60*2**30,
            future_output_bytes=32*m.MIB,admission_control_current_bytes=m.MIB,
            old_output_reserves_reused=False),
        all_existing_reserves_retained=True,old_build_slots_reused=False,
        old_output_reserves_reused=False)


def usage(): return dict(control_bytes=0,output_bytes=0)


def sources():
    inherited={str(m.ROOT/('frozen-fixture-'+str(i)+'.py')):
               fake_pin(m.ROOT/('frozen-fixture-'+str(i)+'.py')) for i in range(171)}
    return inherited,{**inherited,**{str(m.ROOT/name):fake_pin(m.ROOT/name) for name in m.NEW_SOURCE_NAMES}}


class ReserveTests(unittest.TestCase):
    def test_full_envelopes_and_old_reservations_remain(self):
        b=base();v=m.forecast(b,usage(),0)
        expected=(131.5,3.5,259.5,-259.5)
        for key,amount in zip(m.previous.proposal.FIELDS,expected):
            self.assertEqual(v['values'][key]-b['values'][key],int(amount*m.MIB))
        self.assertEqual(v['role_physical_reserve_bytes'],131*m.MIB)
        self.assertEqual(v['role_source_reserve_bytes'],3*m.MIB)
        self.assertEqual(v['implementation_full_reserve_bytes'],m.MIB//2)
        self.assertEqual(v['additional_source_disk_reserve_bytes'],0)
        self.assertEqual(v['additional_fresh_cap_history_free_reserve_bytes'],128*m.MIB)
        self.assertEqual(set(v['gates']),{'fresh','source','history','free','output','control'})
        self.assertTrue(all(v['gates'].values()))

    def test_preparation_is_distinct_from_complete_future_execution(self):
        b=base();p=m.forecast(b,usage(),0,include_future_output=False);e=m.forecast(b,usage(),0)
        for key,delta in zip(m.previous.proposal.FIELDS,[128*m.MIB,0,128*m.MIB,-128*m.MIB]):
            self.assertEqual(e['values'][key]-p['values'][key],delta)
        self.assertEqual(p['future_output_reserve_bytes'],0)
        self.assertEqual(e['future_output_reserve_bytes'],128*m.MIB)
        self.assertEqual(p['root_count'],e['root_count'])

    def test_exact_source_growth_consumes_remaining_not_second_payload(self):
        b=base();v0=m.forecast(b,usage(),0);count=41927
        for key in m.previous.proposal.FIELDS[:3]: b['values'][key]+=count
        b['values'][m.previous.proposal.FIELDS[3]]-=count
        v=m.forecast(b,usage(),count)
        for key in m.previous.proposal.FIELDS:self.assertEqual(v['values'][key],v0['values'][key])
        self.assertEqual(v['implementation_actual_bytes']+v['implementation_remaining_bytes'],m.MIB//2)

    def test_control_growth_consumes_physical_reserve_only_once(self):
        b=base();u=usage();v0=m.forecast(b,u,0);u['control_bytes']=12345
        v=m.forecast(b,u,0)
        for key in m.previous.proposal.FIELDS[:3]: self.assertEqual(v['values'][key],v0['values'][key])
        self.assertEqual(v['values'][m.previous.proposal.FIELDS[3]]-v0['values'][m.previous.proposal.FIELDS[3]],12345)
        self.assertEqual(v['directory_actual_bytes']+v['directory_remaining_bytes'],131*m.MIB)

    def test_additional_cap_reserves_have_original_direction(self):
        b=base();v0=m.forecast(b,usage(),0)
        v=m.forecast(b,usage(),0,proposed_caps=dict(fresh_bytes=6*2**30+7*m.MIB,source_bytes=250*m.MIB))
        for key,delta in zip(m.previous.proposal.FIELDS,[2*m.MIB,0,9*m.MIB,-9*m.MIB]):
            self.assertEqual(v['values'][key]-v0['values'][key],delta)

    def test_inputs_immutable(self):
        b=base();u=usage();bc=copy.deepcopy(b);uc=copy.deepcopy(u)
        m.forecast(b,u,71)
        self.assertEqual(b,bc);self.assertEqual(u,uc)

    def test_proposal_never_grants_authorization(self):
        v=m.forecast(base(),usage(),0)
        for key in ('proposed_caps_authorized','execution_admitted','transport_authorized',
                    'old_output_reserves_reused','old_build_slots_reused'):
            self.assertIs(v[key],False)

    def test_fresh_exact_cap_fails_strict_gate(self):
        b=base();delta=m.forecast(b,usage(),0)['values']['projected_fresh_bytes']-b['values']['projected_fresh_bytes']
        b['values']['projected_fresh_bytes']=m.CAPS['fresh_bytes']-delta
        self.assertFalse(m.forecast(b,usage(),0)['gates']['fresh'])

    def test_source_exact_cap_fails_strict_gate(self):
        b=base();b['values']['projected_source_bytes']=m.CAPS['source_bytes']-7*m.MIB//2
        self.assertFalse(m.forecast(b,usage(),0)['gates']['source'])

    def test_history_exact_cap_fails_strict_gate(self):
        b=base();delta=m.forecast(b,usage(),0)['values']['projected_history_bytes']-b['values']['projected_history_bytes']
        b['values']['projected_history_bytes']=m.previous.proposal.HISTORY_BOUND-delta
        self.assertFalse(m.forecast(b,usage(),0)['gates']['history'])

    def test_free_floor_is_inclusive(self):
        b=base();debit=b['values']['projected_free_after_reserves_bytes']-m.forecast(b,usage(),0)['values']['projected_free_after_reserves_bytes']
        b['values']['projected_free_after_reserves_bytes']=m.previous.proposal.FREE_FLOOR+debit
        self.assertTrue(m.forecast(b,usage(),0)['gates']['free'])
        b['values']['projected_free_after_reserves_bytes']-=1
        self.assertFalse(m.forecast(b,usage(),0)['gates']['free'])

    def test_free_reserve_cannot_be_negative(self):
        b=base();b['values']['projected_free_after_reserves_bytes']=0
        with self.assertRaises(Exception):m.forecast(b,usage(),0)

    def test_old_output_gate_remains(self):
        b=base();b['values']['future_output_bytes']=m.previous.execution.OUTPUT_BOUND
        self.assertFalse(m.forecast(b,usage(),0)['gates']['output'])

    def test_old_control_gate_remains(self):
        b=base();b['values']['admission_control_current_bytes']=m.previous.execution.CONTROL_BOUND
        self.assertFalse(m.forecast(b,usage(),0)['gates']['control'])

    def test_old_reservation_flags_cannot_be_refunded(self):
        for field,value in [('all_existing_reserves_retained',False),('old_build_slots_reused',True),('old_output_reserves_reused',True)]:
            b=base();b[field]=value
            with self.subTest(field=field),self.assertRaises(Exception):m.forecast(b,usage(),0)

    def test_nested_old_refund_flag_rejected(self):
        b=base();b['values']['old_output_reserves_reused']=True
        with self.assertRaises(Exception):m.forecast(b,usage(),0)

    def test_source_envelope_boundaries(self):
        for size in (-1,True,m.EXTERNAL_SOURCE_BOUND,m.EXTERNAL_SOURCE_BOUND+1):
            with self.subTest(size=size),self.assertRaises(Exception):m.forecast(base(),usage(),size)

    def test_stage_flag_requires_boolean(self):
        for value in (0,1,None,'execution'):
            with self.subTest(value=value),self.assertRaises(Exception):m.forecast(base(),usage(),0,include_future_output=value)

    def test_caps_cannot_refund_old_history_or_source_reserves(self):
        for key in m.CAPS:
            caps=dict(m.CAPS);caps[key]=m.REFERENCE_CAPS[key]-1
            with self.subTest(key=key),self.assertRaises(Exception):m.forecast(base(),usage(),0,proposed_caps=caps)

    def test_cap_shape_and_integer_types(self):
        for mutation in ('missing','extra','boolean','negative'):
            caps=dict(m.CAPS)
            if mutation=='missing':caps.pop('source_bytes')
            elif mutation=='extra':caps['threads']=1
            elif mutation=='boolean':caps['fresh_bytes']=True
            else:caps['source_bytes']=-1
            with self.subTest(mutation=mutation),self.assertRaises(Exception):m.forecast(base(),usage(),0,proposed_caps=caps)


class BoundaryTests(unittest.TestCase):
    def test_all_old_roots_and_new_roots_have_fixed_order(self):
        b=base();self.assertEqual(m.roots(b['root_paths']),b['root_paths']+[str(m.C),str(m.OUT)])

    def test_missing_duplicate_or_reused_root_rejected(self):
        for mode in ('missing','duplicate','control','output'):
            paths=base()['root_paths']
            if mode=='missing':paths.pop()
            elif mode=='duplicate':paths[1]=paths[0]
            elif mode=='control':paths[0]=str(m.C)
            else:paths[0]=str(m.OUT)
            with self.subTest(mode=mode),self.assertRaises(Exception):m.roots(paths)

    def test_nested_new_and_old_roots_rejected(self):
        for value in (str(m.C.parent),str(m.C/'child'),str(m.OUT/'child'),'/private/tmp/forward-retained-1/child'):
            paths=base()['root_paths'];paths[0]=value
            with self.subTest(value=value),self.assertRaises(Exception):m.roots(paths)

    def test_noncanonical_root_rejected(self):
        for value in ('relative','//private/tmp/foo','/private/tmp/../foo','/private/tmp/foo/'):
            paths=base()['root_paths'];paths[0]=value
            with self.subTest(value=value),self.assertRaises(Exception):m.roots(paths)

    def test_no_new_output_is_allowed_before_plan(self):
        u=usage();u['output_bytes']=1
        with self.assertRaises(Exception):m.forecast(base(),u,0)

    def test_control_exact_bound_rejected(self):
        u=usage();u['control_bytes']=m.CONTROL_BOUND
        with self.assertRaises(Exception):m.forecast(base(),u,0)

    def test_usage_requires_exact_nonnegative_integers(self):
        for mutation in ('missing','extra','negative','boolean'):
            u=usage()
            if mutation=='missing':u.pop('output_bytes')
            elif mutation=='extra':u['source_bytes']=0
            elif mutation=='negative':u['control_bytes']=-1
            else:u['output_bytes']=False
            with self.subTest(mutation=mutation),self.assertRaises(Exception):m.forecast(base(),u,0)

    def test_inventory_absent_is_readonly(self):
        with tempfile.TemporaryDirectory(dir="/private/tmp") as folder:
            p=Path(folder)/'absent'
            self.assertEqual(m.inventory(p,32,require_absent=True),{})
            self.assertFalse(p.exists())

    def test_existing_empty_output_is_still_consumed(self):
        with tempfile.TemporaryDirectory(dir="/private/tmp") as folder:
            with self.assertRaises(Exception):m.inventory(Path(folder),32,require_absent=True)

    def test_all_control_suffixes_counted(self):
        with tempfile.TemporaryDirectory(dir="/private/tmp") as folder:
            p=Path(folder);(p/'nested').mkdir()
            for name in ('raw.bin','log','nested/evidence.gz'):(p/name).write_bytes(b'123')
            result=m.inventory(p,10)
            self.assertEqual(len(result),3);self.assertEqual(sum(v['size_bytes'] for v in result.values()),9)

    def test_inventory_exact_cap_rejected(self):
        with tempfile.TemporaryDirectory(dir="/private/tmp") as folder:
            p=Path(folder);(p/'record').write_bytes(b'123')
            with self.assertRaises(Exception):m.inventory(p,3)

    def test_inventory_symlink_rejected(self):
        with tempfile.TemporaryDirectory(dir="/private/tmp") as folder:
            p=Path(folder);(p/'raw').write_bytes(b'1');(p/'alias').symlink_to(p/'raw')
            with self.assertRaises(Exception):m.inventory(p,32)

    def test_inventory_hardlink_rejected(self):
        with tempfile.TemporaryDirectory(dir="/private/tmp") as folder:
            p=Path(folder);(p/'raw').write_bytes(b'1');os.link(p/'raw',p/'alias')
            with self.assertRaises(Exception):m.inventory(p,32)

    def test_inventory_fifo_rejected(self):
        with tempfile.TemporaryDirectory(dir="/private/tmp") as folder:
            p=Path(folder);os.mkfifo(p/'fifo')
            with self.assertRaises(Exception):m.inventory(p,32)

    def test_control_regular_file_rejected(self):
        with tempfile.TemporaryDirectory(dir="/private/tmp") as folder:
            p=Path(folder)/'file';p.write_bytes(b'1')
            with self.assertRaises(Exception):m.inventory(p,32)


class SourceTests(unittest.TestCase):
    def test_exact_171_plus_eight_closure(self):
        old,all_sources=sources();self.assertEqual(m.validate_sources(all_sources,old),56)
        self.assertEqual(len(all_sources),179)

    def test_old_identity_change_rejected(self):
        old,all_sources=sources();all_sources=copy.deepcopy(all_sources)
        all_sources[next(iter(old))]['identity'][1]+=1
        with self.assertRaises(Exception):m.validate_sources(all_sources,old)

    def test_missing_new_source_rejected(self):
        old,all_sources=sources();all_sources.pop(str(m.ROOT/m.NEW_SOURCE_NAMES[-1]))
        with self.assertRaises(Exception):m.validate_sources(all_sources,old)

    def test_unknown_source_rejected(self):
        old,all_sources=sources();all_sources['/unknown.py']=fake_pin('/unknown.py')
        with self.assertRaises(Exception):m.validate_sources(all_sources,old)

    def test_relabelled_pin_path_rejected(self):
        old,all_sources=sources();all_sources[str(m.ROOT/m.NEW_SOURCE_NAMES[0])]['path']='/wrong.py'
        with self.assertRaises(Exception):m.validate_sources(all_sources,old)

    def test_source_envelope_checked_as_sum(self):
        old,all_sources=sources()
        for name in m.NEW_SOURCE_NAMES:all_sources[str(m.ROOT/name)]['size_bytes']=m.EXTERNAL_SOURCE_BOUND//8
        with self.assertRaises(Exception):m.validate_sources(all_sources,old)

    def test_current_sources_declares_exact_full_union(self):
        old,all_sources=sources();anchors={'basis':'fixture'}
        with patch.object(m,'frozen_basis',return_value=(dict(source_pins=old),anchors)), \
             patch.object(m,'pin',side_effect=lambda path,check:all_sources[str(path)]), \
             patch.object(m.previous.execution,'validate_dynamic_sources') as dynamic:
            result,actual=m.current_sources()
            self.assertEqual(result,all_sources);self.assertEqual(actual,anchors)
            dynamic.assert_called_once_with(all_sources)

    def test_unknown_dynamic_import_is_not_hidden(self):
        module=types.SimpleNamespace(__file__=str(m.ROOT/'unknown_dynamic_module.py'))
        with patch.dict(m.previous.execution.sys.modules,{'synthetic_unknown':module}):
            with self.assertRaises(Exception):m.previous.execution.validate_dynamic_sources({})
            self.assertEqual(module.__file__,str(m.ROOT/'unknown_dynamic_module.py'))

    def test_union_manifest_has_plan_readback_criteria_and_resource_pairs(self):
        self.assertEqual(len(set(m.NEW_SOURCE_NAMES)),8)
        for stem in ('a1b2a3_prefix_forward_plan','a1b2a3_prefix_forward_plan_resources',
                     'a1b2a3_prefix_forward_readback','a1b2a3_prefix_forward_criteria'):
            for prefix in ('','test_'):
                self.assertIn('validation/axial_material/'+prefix+stem+'.py',m.NEW_SOURCE_NAMES)

    def test_full_union_passed_to_lower_collector_without_frozen_full_wrapper(self):
        gate,_=m.read(m.previous.C/'BUILD_GATE.json.gz')
        full={**gate['source_pins'],**{str(m.ROOT/name):fake_pin(m.ROOT/name) for name in m.NEW_SOURCE_NAMES}}
        old_actual=sum(full[str(m.ROOT/name)]['size_bytes'] for name in m.previous.NEW_SOURCE_NAMES)
        lower=dict(root_paths=['/private/tmp/low-retained-'+str(i) for i in range(186)])
        role_usage=m.previous.zero_usage();values={'fixture':'measured'}
        with patch.object(m.previous,'retained_resources',return_value=lower) as collect, \
             patch.object(m.previous,'scan_roles',return_value=role_usage), \
             patch.object(m.previous,'project_budget',return_value=values) as project, \
             patch.object(m.previous,'full_resources',side_effect=AssertionError('frozen wrapper must not run')):
            result=m.retained_ledger(full,lambda:None)
            self.assertEqual(collect.call_args.args[0],full)
            project.assert_called_once_with(lower,role_usage,old_actual)
            self.assertEqual(result['source_pins'],full)
            self.assertEqual(len(result['root_paths']),190)
            self.assertTrue(result['all_existing_reserves_retained'])

    def test_retained_role_change_is_rejected(self):
        gate,_=m.read(m.previous.C/'BUILD_GATE.json.gz')
        lower=dict(root_paths=['/private/tmp/low-retained-'+str(i) for i in range(186)])
        first=m.previous.zero_usage();second=m.previous.zero_usage();second['control']['bytes']=1
        with patch.object(m.previous,'retained_resources',return_value=lower), \
             patch.object(m.previous,'scan_roles',side_effect=[first,second]), \
             patch.object(m.previous,'project_budget',return_value={}):
            with self.assertRaises(Exception):m.retained_ledger(gate['source_pins'],lambda:None)

    def test_all_projected_fields_reject_boolean_or_negative_bytes(self):
        for key in m.previous.proposal.FIELDS:
            for value in (True,-1):
                b=base();b['values'][key]=value
                with self.subTest(key=key,value=value),self.assertRaises(Exception):m.forecast(b,usage(),0)

    def test_historical_output_and_control_bytes_reject_boolean(self):
        for key in ('future_output_bytes','admission_control_current_bytes'):
            b=base();b['values'][key]=False
            with self.subTest(key=key),self.assertRaises(Exception):m.forecast(b,usage(),0)

    def test_current_sources_preserves_frozen_basis_object(self):
        old,all_sources=sources();before=copy.deepcopy(old)
        with patch.object(m,'frozen_basis',return_value=(dict(source_pins=old),{})), \
             patch.object(m,'pin',side_effect=lambda path,check:all_sources[str(path)]), \
             patch.object(m.previous.execution,'validate_dynamic_sources'):
            m.current_sources()
        self.assertEqual(old,before)


if __name__=='__main__':unittest.main()
