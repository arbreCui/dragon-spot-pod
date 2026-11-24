"""Pure full-envelope, stage and live-observer arithmetic regression tests."""
import copy
import os
from pathlib import Path
import tempfile
import types
import unittest
from unittest.mock import patch

import a1b2a3_prefix_forward_execution_resources as m


def pin(path,size=7):return dict(path=str(path),size_bytes=size,sha256='a'*64,identity=[1,2,3,1,size,4,5])
def base():
    return dict(root_paths=[*['/private/tmp/retained-execution-'+str(i) for i in range(190)],str(m.prior.C),str(m.OUT)],
        values=dict(projected_fresh_bytes=5*2**30,projected_source_bytes=240*m.MIB,
            projected_history_bytes=40*2**30,projected_free_after_reserves_bytes=60*2**30,
            old_output_reserves_reused=False),plan_forecast=dict(gates=dict(control=True,output=True)),
        all_existing_reserves_retained=True,old_build_slots_reused=False,old_output_reserves_reused=False)
def forecast(b=None,**kwargs):
    args=dict(control_bytes=0,output_bytes=0,implementation_bytes=0,phase='before-output');args.update(kwargs)
    return m.forecast(base() if b is None else b,**args)
def sources():
    inherited={str(m.ROOT/('old-execution-fixture-'+str(i)+'.py')):
               pin(m.ROOT/('old-execution-fixture-'+str(i)+'.py')) for i in range(179)}
    added={str(m.FOLDER/name):pin(m.FOLDER/name) for name in m.EXPECTED_NAMES}
    return inherited,{**inherited,**added}
def live():
    f=forecast(phase='output-present',output_bytes=100,control_bytes=200)
    return dict(schema=m.SCHEMA,values=f['values'],proposed_caps=dict(m.CAPS),
        filesystem_free_bytes=70*2**30,baseline_open_unlinked_bytes=400)


class EnvelopeTests(unittest.TestCase):
    def test_only_new_control_source_and_cap_delta_added(self):
        b=base();f=forecast(b)
        for key,delta in zip(m.FIELDS,[12.5,4.5,12.5,-12.5]):
            self.assertEqual(f['values'][key]-b['values'][key],int(delta*m.MIB))
        self.assertEqual(f['additional_future_output_bytes'],0)
        self.assertEqual(f['values']['execution_added_future_output_bytes'],0)
        self.assertEqual(f['values']['new_output_full_bytes'],128*m.MIB)
        self.assertEqual(f['values']['execution_added_control_reserve_bytes'],4*m.MIB)
        self.assertTrue(all(f['gates'].values()))

    def test_new_source_actual_consumes_new_envelope_once(self):
        before=forecast();b=base();count=123456
        for key in m.FIELDS[:3]:b['values'][key]+=count
        b['values'][m.FIELDS[3]]-=count
        after=forecast(b,implementation_bytes=count)
        for key in m.FIELDS:self.assertEqual(after['values'][key],before['values'][key])
        self.assertEqual(after['values']['execution_implementation_actual_bytes']+
                         after['values']['execution_implementation_remaining_bytes'],m.MIB//2)

    def test_unused_old_source_envelope_not_reused(self):
        f=forecast();self.assertEqual(f['values']['execution_added_source_envelope_bytes'],m.MIB//2)
        self.assertFalse(m.policy(m.CAPS)['old_source_envelope_reused'])

    def test_staged_input_actual_does_not_add_another_output_reserve(self):
        before=forecast();after=forecast(output_bytes=36525640,phase='staged-inputs')
        for key in m.FIELDS:self.assertEqual(after['values'][key],before['values'][key])
        self.assertEqual(after['values']['new_output_remaining_bytes'],m.OUTPUT_BOUND-36525640)

    def test_control_actual_only_reduces_remaining_free_reserve(self):
        before=forecast();after=forecast(control_bytes=23456)
        for key in m.FIELDS[:3]:self.assertEqual(after['values'][key],before['values'][key])
        self.assertEqual(after['values'][m.FIELDS[3]]-before['values'][m.FIELDS[3]],23456)

    def test_old_248mib_reference_can_report_source_refusal(self):
        b=base();b['values']['projected_source_bytes']=int(247.5*m.MIB)
        f=forecast(b,proposed_caps=dict(m.REFERENCE_CAPS))
        self.assertFalse(f['gates']['source']);self.assertIn('source',f['budget_blocks'])
        self.assertFalse(f['proposed_caps_authorized'])

    def test_complete_proposed_budget_reports_old_caps_as_comparison_only(self):
        b=base();b['values']['projected_source_bytes']=int(247.5*m.MIB)
        f=forecast(b)
        self.assertTrue(f['gates']['source']);self.assertFalse(f['old_reference_gates']['source'])
        self.assertEqual(f['old_reference_blocks'],['source'])
        self.assertTrue(f['old_caps_comparison_only'])
        self.assertTrue(f['old_cap_comparison_uses_complete_proposed_envelopes'])

    def test_new_cap_increase_keeps_history_free_reserve(self):
        before=forecast();caps=dict(m.CAPS);caps['fresh_bytes']+=128*m.MIB;caps['source_bytes']+=2*m.MIB
        after=forecast(proposed_caps=caps)
        for key,delta in zip(m.FIELDS,[2*m.MIB,0,130*m.MIB,-130*m.MIB]):
            self.assertEqual(after['values'][key]-before['values'][key],delta)

    def test_no_cap_refund(self):
        for key in m.CAPS:
            caps=dict(m.CAPS);caps[key]=m.REFERENCE_CAPS[key]-1
            with self.subTest(key=key),self.assertRaises(Exception):forecast(proposed_caps=caps)

    def test_caps_reject_boolean_missing_and_unknown(self):
        for mode in ('boolean','missing','extra'):
            caps=dict(m.CAPS)
            if mode=='boolean':caps['fresh_bytes']=True
            elif mode=='missing':caps.pop('source_bytes')
            else:caps['ignored']=0
            with self.subTest(mode=mode),self.assertRaises(Exception):forecast(proposed_caps=caps)

    def test_exact_caps_accepts_only_proposed_values(self):
        m.exact_caps(m.CAPS['fresh_bytes'],m.CAPS['source_bytes'])
        for a,b in ((6*2**30,248*m.MIB),(True,256*m.MIB),(6*2**30+1,256*m.MIB)):
            with self.assertRaises(Exception):m.exact_caps(a,b)

    def test_strict_fresh_source_history_caps(self):
        for field,gate,bound in ((m.FIELDS[0],'fresh',m.CAPS['fresh_bytes']),
                (m.FIELDS[1],'source',m.CAPS['source_bytes']),
                (m.FIELDS[2],'history',m.prior.previous.proposal.HISTORY_BOUND)):
            b=base();delta=forecast(b)['values'][field]-b['values'][field];b['values'][field]=bound-delta
            with self.subTest(gate=gate):self.assertFalse(forecast(b)['gates'][gate])

    def test_free_floor_inclusive(self):
        b=base();debit=b['values'][m.FIELDS[3]]-forecast(b)['values'][m.FIELDS[3]]
        b['values'][m.FIELDS[3]]=m.prior.previous.proposal.FREE_FLOOR+debit
        self.assertTrue(forecast(b)['gates']['free']);b['values'][m.FIELDS[3]]-=1
        self.assertFalse(forecast(b)['gates']['free'])

    def test_free_reserve_cannot_underflow(self):
        b=base();b['values'][m.FIELDS[3]]=1
        with self.assertRaises(Exception):forecast(b)

    def test_all_old_reservations_remain(self):
        for key,value in (('all_existing_reserves_retained',False),('old_build_slots_reused',True),('old_output_reserves_reused',True)):
            b=base();b[key]=value
            with self.subTest(key=key),self.assertRaises(Exception):forecast(b)
        b=base();b['values']['old_output_reserves_reused']=True
        with self.assertRaises(Exception):forecast(b)

    def test_old_control_and_output_gate_failures_survive(self):
        for key in ('control','output'):
            b=base();b['plan_forecast']['gates'][key]=False
            with self.subTest(key=key):self.assertFalse(forecast(b)['gates'][key])

    def test_output_control_source_strict_boundaries(self):
        for key,bound in (('control_bytes',m.CONTROL_BOUND),('output_bytes',m.OUTPUT_BOUND),
                          ('implementation_bytes',m.EXTERNAL_SOURCE_BOUND)):
            for value in (bound,-1,True):
                with self.subTest(key=key,value=value),self.assertRaises(Exception):forecast(**{key:value})

    def test_before_output_cannot_contain_staged_bytes(self):
        with self.assertRaises(Exception):forecast(output_bytes=1)

    def test_phase_must_be_known(self):
        for phase in ('prepared','after',None):
            with self.subTest(phase=phase),self.assertRaises(Exception):forecast(phase=phase)

    def test_forecast_does_not_mutate_base(self):
        b=base();before=copy.deepcopy(b);forecast(b,implementation_bytes=123)
        self.assertEqual(b,before)

    def test_resource_measurement_grants_no_transport(self):
        f=forecast()
        for key in ('proposed_caps_authorized','execution_admitted','transport_authorized'):
            self.assertIs(f[key],False)


class PathAndSourceTests(unittest.TestCase):
    def test_193_roots_keep_same_prepaid_output(self):
        b=base();paths=m.roots(b['root_paths'])
        self.assertEqual(paths,b['root_paths']+[str(m.C)]);self.assertEqual(paths.count(str(m.OUT)),1)
        self.assertNotIn(str(m.CONTEXT),paths)

    def test_missing_duplicate_and_reused_roots_rejected(self):
        for mode in ('missing','duplicate','new-control','missing-output'):
            paths=base()['root_paths']
            if mode=='missing':paths.pop()
            elif mode=='duplicate':paths[0]=paths[1]
            elif mode=='new-control':paths[0]=str(m.C)
            else:paths[-1]='/private/tmp/replacement-output'
            with self.subTest(mode=mode),self.assertRaises(Exception):m.roots(paths)

    def test_nested_and_noncanonical_roots_rejected(self):
        for value in (str(m.C/'nested'),str(m.OUT.parent),'relative','/private/tmp/a/../b','//private/tmp/a'):
            paths=base()['root_paths'];paths[0]=value
            with self.subTest(value=value),self.assertRaises(Exception):m.roots(paths)

    def test_source_union_exact_179_plus_ten(self):
        old,all_sources=sources();self.assertEqual(m.validate_sources(all_sources,old),70)
        self.assertEqual(len(all_sources),189)

    def test_changed_frozen_identity_refused(self):
        old,all_sources=sources();all_sources=copy.deepcopy(all_sources)
        all_sources[next(iter(old))]['identity'][1]+=1
        with self.assertRaises(Exception):m.validate_sources(all_sources,old)

    def test_missing_or_unexpected_source_refused(self):
        for mode in ('missing','extra','path'):
            old,all_sources=sources();name=str(m.FOLDER/m.EXPECTED_NAMES[0])
            if mode=='missing':all_sources.pop(name)
            elif mode=='extra':all_sources['/new.py']=pin('/new.py')
            else:all_sources[name]['path']='/different.py'
            with self.subTest(mode=mode),self.assertRaises(Exception):m.validate_sources(all_sources,old)

    def test_source_envelope_is_complete_sum(self):
        old,all_sources=sources()
        for name in m.EXPECTED_NAMES:all_sources[str(m.FOLDER/name)]['size_bytes']=m.EXTERNAL_SOURCE_BOUND
        with self.assertRaises(Exception):m.validate_sources(all_sources,old)

    def test_current_sources_declares_union_without_unloading_modules(self):
        old,all_sources=sources();required=[m.FOLDER/name for name in m.EXPECTED_NAMES]
        with patch.object(m,'frozen_basis',return_value=dict(sources=old)), \
             patch.object(m,'required_sources',return_value=required), \
             patch.object(m,'pin',side_effect=lambda p,c:all_sources[str(p)]), \
             patch.object(m.prior.previous.execution,'validate_dynamic_sources') as check:
            self.assertEqual(m.current_sources(),all_sources);check.assert_called_once_with(all_sources)

    def test_unknown_dynamic_import_rejected(self):
        module=types.SimpleNamespace(__file__=str(m.ROOT/'unlisted_runtime.py'))
        with patch.dict(m.prior.previous.execution.sys.modules,{'unlisted_runtime':module}):
            with self.assertRaises(Exception):m.prior.previous.execution.validate_dynamic_sources({})
            self.assertEqual(module.__file__,str(m.ROOT/'unlisted_runtime.py'))

    def test_before_output_and_staged_phase_require_correct_path_state(self):
        with tempfile.TemporaryDirectory(dir='/private/tmp') as folder:
            out=Path(folder)/'out'
            with patch.object(m,'OUT',out):
                m.output_phase('before-output')
                with self.assertRaises(Exception):m.output_phase('staged-inputs')
                out.mkdir();m.output_phase('staged-inputs')
                with self.assertRaises(Exception):m.output_phase('before-output')


class StageTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(dir='/private/tmp');self.addCleanup(self.temp.cleanup)
        self.out=Path(self.temp.name)/'out';self.context=self.out/'context';self.context.mkdir(parents=True)
        self.patches=[patch.object(m,'OUT',self.out),patch.object(m,'CONTEXT',self.context)]
        for p in self.patches:p.start();self.addCleanup(p.stop)
        inputs={}
        for i in range(10):
            path=self.context/('input-'+str(i));path.write_bytes(bytes([i])*3)
            observed=m.pin(path);inputs['original-'+str(i)]=dict(observed,path='/original/'+path.name)
        deck=self.context/'axial.deck';deck.write_bytes(b'deck')
        self.basis=dict(plan=dict(evidence=dict(original_input_pins=inputs,deck_pin=dict(m.pin(deck),path='/original/axial.deck'))))
    def inventory(self):return m.output_inventory()
    def test_exact_eleven_staged_files(self):m.validate_stage(self.inventory(),self.basis)
    def test_missing_input_rejected(self):
        (self.context/'input-0').unlink()
        with self.assertRaises(Exception):m.validate_stage(self.inventory(),self.basis)
    def test_changed_input_bytes_rejected(self):
        (self.context/'input-0').write_bytes(b'xyz')
        with self.assertRaises(Exception):m.validate_stage(self.inventory(),self.basis)
    def test_extra_output_file_rejected_during_staging(self):
        (self.out/'axial.log').write_bytes(b'log')
        with self.assertRaises(Exception):m.validate_stage(self.inventory(),self.basis)
    def test_empty_extra_directory_rejected(self):
        (self.out/'unexpected').mkdir()
        with self.assertRaises(Exception):m.validate_stage(self.inventory(),self.basis)
    def test_nested_empty_directory_rejected(self):
        (self.context/'unexpected').mkdir()
        with self.assertRaises(Exception):m.validate_stage(self.inventory(),self.basis)
    def test_symlink_output_rejected(self):
        (self.out/'alias').symlink_to(self.context/'input-0')
        with self.assertRaises(Exception):self.inventory()
    def test_hardlink_output_rejected(self):
        os.link(self.context/'input-0',self.out/'alias')
        with self.assertRaises(Exception):self.inventory()
    def test_fifo_output_rejected(self):
        os.mkfifo(self.out/'fifo')
        with self.assertRaises(Exception):self.inventory()
    def test_output_context_charged_as_part_of_single_output(self):
        inventory=self.inventory();self.assertEqual(sum(p['size_bytes'] for p in inventory.values()),34)
        self.assertEqual(len(inventory),11)


class LiveUsageTests(unittest.TestCase):
    def test_growth_consumes_free_reserve_without_second_fresh_charge(self):
        full=live();delta=70
        row=m.light_usage(full,output_bytes=150,control_bytes=220,
            filesystem_free_bytes=full['filesystem_free_bytes']-delta,open_unlinked_bytes=400,log_bytes=0)
        for key in m.FIELDS:self.assertEqual(row['values'][key],full['values'][key])
        self.assertFalse(row['historical_roots_rescanned']);self.assertFalse(row['source_pins_checked_here'])

    def test_unlinked_growth_and_release_affect_fresh_once(self):
        full=live()
        for count in (0,4888):
            row=m.light_usage(full,output_bytes=100,control_bytes=200,
                filesystem_free_bytes=full['filesystem_free_bytes'],open_unlinked_bytes=count,log_bytes=0)
            self.assertEqual(row['values'][m.FIELDS[0]]-full['values'][m.FIELDS[0]],count-400)

    def test_output_control_and_log_caps_stop_live_work(self):
        full=live()
        for gate,kwargs in [('output',dict(output_bytes=m.OUTPUT_BOUND)),('control',dict(control_bytes=m.CONTROL_BOUND)),
                            ('log',dict(log_bytes=m.LOG_BOUND))]:
            args=dict(output_bytes=100,control_bytes=200,filesystem_free_bytes=full['filesystem_free_bytes'],
                      open_unlinked_bytes=400,log_bytes=0);args.update(kwargs)
            with self.subTest(gate=gate):self.assertFalse(m.light_usage(full,**args)['gates'][gate])

    def test_negative_boolean_measurement_rejected(self):
        full=live()
        for key in ('output_bytes','control_bytes','filesystem_free_bytes','open_unlinked_bytes','log_bytes'):
            for value in (-1,True):
                args=dict(output_bytes=100,control_bytes=200,filesystem_free_bytes=full['filesystem_free_bytes'],
                          open_unlinked_bytes=400,log_bytes=0);args[key]=value
                with self.subTest(key=key,value=value),self.assertRaises(Exception):m.light_usage(full,**args)

    def test_wrong_full_schema_rejected(self):
        full=live();full['schema']='old'
        with self.assertRaises(Exception):m.light_usage(full,output_bytes=0,control_bytes=0,
            filesystem_free_bytes=1,open_unlinked_bytes=0,log_bytes=0)

    def test_owned_fd_observer_is_childless_existing_implementation(self):
        with patch.object(m.prior.previous.execution,'owned_open_unlinked',return_value={'observed':7}) as observe:
            check=lambda:None;self.assertEqual(m.owned_open_unlinked([123],check),{'observed':7})
            observe.assert_called_once_with([123],check)

    def test_policy_preserves_readonly_boundary_and_complete_accounting(self):
        p=m.policy(m.CAPS)
        self.assertEqual(p['charged_root_count'],193);self.assertEqual(p['inherited_root_count'],192)
        self.assertEqual(p['existing_output_reserve_bytes'],128*m.MIB)
        self.assertEqual(p['execution_added_output_reserve_bytes'],0)
        self.assertTrue(p['dynamic_source_inventory_not_hidden'])
        self.assertFalse(p['frozen_plan_checker_rerun']);self.assertFalse(p['resource_authorization_checked'])
        self.assertFalse(p['new_transport_authorization_checked'])


if __name__=='__main__':unittest.main()
