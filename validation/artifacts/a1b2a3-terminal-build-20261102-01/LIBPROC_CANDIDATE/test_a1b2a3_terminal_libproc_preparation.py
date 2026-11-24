"""Pure complete-ledger and explicit-authority regressions for libproc build."""
from __future__ import annotations
import copy
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE),str(HERE.parent)]
import a1b2a3_terminal_libproc_resources as r
import a1b2a3_terminal_libproc_preparation as p


def old_values():
    return dict(r.OLD_VALUES, projected_free_after_reserves_bytes=40*2**30)


def forecast(values,**kwargs):
    inherited = dict.fromkeys(('fresh','source','history','free','output','control','log'),True)
    return r.forecast(values,inherited_gates=inherited,**kwargs)


def old_roots():
    return sorted([str(r.PATHS['candidate']), *('/synthetic/root-'+str(i) for i in range(220))])


def source_maps():
    old = {str(r.ROOT/'synthetic'/('frozen-'+str(i)+'.py')):
        dict(path=str(r.ROOT/'synthetic'/('frozen-'+str(i)+'.py')),sha256='a'*64,size_bytes=1)
        for i in range(287)}
    new = dict(old)
    new.update({str(r.HERE/name):dict(path=str(r.HERE/name),sha256='b'*64,size_bytes=2)
                for name in r.NEW_SOURCE_NAMES})
    return old,new


class ResourceArithmeticTests(unittest.TestCase):
    def test_new_four_roots_preserve_candidate_and_all_old_roots(self):
        before = old_roots(); after = r.complete_roots(dict(root_paths=before))
        self.assertEqual((len(before),len(after)),(221,225))
        self.assertEqual(set(after)-set(before),set(r.NEW_RESOURCE_PATHS.values()))
        self.assertTrue(set(before)<set(after))
        self.assertEqual(after.count(r.PATHS['candidate']),1)
        self.assertNotIn('candidate',r.NEW_RESOURCE_PATHS)
        self.assertEqual(set(r.NEW_RESOURCE_PATHS),{'export','build','control','backup'})
        self.assertEqual(set(r.PATHS),{'export','build','candidate','control'})

    def test_omitted_duplicate_overlapping_or_replaced_old_root_refused(self):
        for kind in ('missing','duplicate','overlap','candidate','new-overlap'):
            roots = old_roots()
            if kind == 'missing': roots.pop()
            elif kind == 'duplicate': roots[-1] = roots[-2]
            elif kind == 'overlap': roots[-1] = roots[-2]+'/nested'
            elif kind == 'candidate': roots.remove(r.PATHS['candidate']); roots.append('/synthetic/replacement')
            else: roots[-1] = r.NEW_RESOURCE_PATHS['control']
            with self.subTest(kind=kind),self.assertRaises(ValueError): r.complete_roots(dict(root_paths=roots))

    def test_full_envelopes_and_cap_deltas_are_charged_without_refunding_history(self):
        before = old_values(); result = forecast(before); values = result['values']
        self.assertEqual(result['added_physical_bytes'],553*2**20)
        self.assertEqual(result['added_source_bytes'],73*2**20)
        self.assertEqual(result['source_cap_delta_bytes'],73*2**20)
        self.assertEqual(result['fresh_cap_delta_bytes'],640*2**20)
        self.assertEqual(values['projected_fresh_bytes'],before['projected_fresh_bytes']+626*2**20)
        self.assertEqual(values['projected_source_bytes'],before['projected_source_bytes']+73*2**20)
        self.assertEqual(values['projected_history_bytes'],before['projected_history_bytes']+1266*2**20)
        self.assertEqual(values['projected_free_after_reserves_bytes'],before['projected_free_after_reserves_bytes']-1266*2**20)
        self.assertEqual(before,old_values())
        self.assertEqual(result['reused_candidate_reserve_bytes'],96*2**20)
        self.assertEqual(result['added_native_reserve_bytes'],0)
        self.assertEqual(result['added_output_reserve_bytes'],0)
        self.assertTrue(result['all_old_roots_and_reserves_retained'])
        self.assertTrue(all(result['gates'].values()))
        for key in r.NOT_ADMITTED: self.assertIs(result[key],False)

    def test_actual_materialization_only_credits_free_space_not_workset_or_sources(self):
        base = forecast(old_values())
        observed = forecast(old_values(),current_free=80*2**30-12345,
            baseline_free=80*2**30,materialized_delta=12345)
        self.assertEqual(base,observed)
        changed = forecast(old_values(),current_free=80*2**30-12345,
            baseline_free=80*2**30,materialized_delta=12000)
        for key in r.OLD_VALUES: self.assertEqual(changed['values'][key],base['values'][key])
        self.assertEqual(changed['values']['projected_free_after_reserves_bytes'],
                         base['values']['projected_free_after_reserves_bytes']-345)
        with self.assertRaises(ValueError): forecast(old_values(),current_free=80*2**30)

    def test_open_unlinked_bytes_still_count_and_exact_fresh_cap_fails(self):
        base = forecast(old_values())
        one = forecast(old_values(),open_unlinked_delta=4097)
        self.assertEqual(one['values']['projected_fresh_bytes'],base['values']['projected_fresh_bytes']+4097)
        gap = r.CAPS['fresh_bytes']-base['values']['projected_fresh_bytes']
        exact_cap = forecast(old_values(),open_unlinked_delta=gap)
        self.assertFalse(exact_cap['gates']['fresh'])
        self.assertIn('fresh',exact_cap['budget_blocks'])

    def test_ledger_cannot_remove_old_reserves_to_fit_new_scope(self):
        for key in r.OLD_VALUES:
            value = old_values(); value[key] -= 1
            with self.subTest(key=key),self.assertRaises(ValueError): forecast(value)
        value = old_values(); value['projected_free_after_reserves_bytes'] = 8*2**30
        result = forecast(value)
        self.assertFalse(result['gates']['free'])
        self.assertIn('free',result['budget_blocks'])

    def test_every_inherited_gate_must_be_explicitly_and_exactly_true(self):
        inherited = dict.fromkeys(('fresh','source','history','free','output','control','log'),True)
        for key in inherited:
            for new in (False,1,None):
                bad = dict(inherited); bad[key] = new
                with self.subTest(key=key,new=new),self.assertRaises(ValueError):
                    r.forecast(old_values(),inherited_gates=bad)
        for bad in ({},dict(inherited,unknown=True)):
            with self.assertRaises(ValueError): r.forecast(old_values(),inherited_gates=bad)


class SourceUnionTests(unittest.TestCase):
    def test_287_frozen_sources_plus_exact_nine_only(self):
        old,new = source_maps()
        self.assertIs(r.validate_source_union(old,new,modules=[]),new)
        self.assertEqual((r.OLD_SOURCE_COUNT,r.SOURCE_COUNT,r.ROOT_COUNT),(287,296,225))
        self.assertEqual(len(r.NEW_SOURCE_NAMES),9)
        self.assertEqual(len(set(r.NEW_SOURCE_NAMES)),9)
        self.assertTrue(all(Path(name).parent==Path('.') for name in r.NEW_SOURCE_NAMES))

    def test_mutating_frozen_pin_or_relabeling_new_source_never_passes_union(self):
        for kind in ('old','missing','extra','rename','path','old-count'):
            old,new = source_maps(); key = next(iter(old))
            if kind == 'old': new[key] = dict(new[key],sha256='f'*64)
            elif kind == 'missing': new.pop(str(r.HERE/r.NEW_SOURCE_NAMES[0]))
            elif kind == 'extra': new['/synthetic/extra.py'] = dict(path='/synthetic/extra.py')
            elif kind == 'rename':
                row = new.pop(str(r.HERE/r.NEW_SOURCE_NAMES[0])); row['path'] = '/synthetic/renamed.py'
                new[row['path']] = row
            elif kind == 'path': new[str(r.HERE/r.NEW_SOURCE_NAMES[0])]['path'] = '/synthetic/wrong.py'
            else: old.pop(key)
            with self.subTest(kind=kind),self.assertRaises(ValueError): r.validate_source_union(old,new,modules=[])

    def test_dynamic_import_gate_rejects_undeclared_project_source_only(self):
        old,new = source_maps(); declared = next(iter(new))
        r.validate_source_union(old,new,modules=[SimpleNamespace(__file__=declared),
            SimpleNamespace(__file__='/outside/stdlib.py'),SimpleNamespace()])
        with self.assertRaises(ValueError):
            r.validate_source_union(old,new,modules=[SimpleNamespace(__file__=str(r.ROOT/'undeclared.py'))])


class AuthorityTests(unittest.TestCase):
    def test_exact_positive_authority_is_bound_to_all_current_sources(self):
        _,sources = source_maps()
        auth = p.authorization_template('Synthetic explicit fixture authorization only.',sources)
        self.assertIs(p.validate_authorization(auth,sources),auth)
        self.assertEqual(auth['approved_caps'],dict(fresh_bytes=9*2**30,source_bytes=591*2**20))
        self.assertEqual(auth['scope'],str(p.C))
        self.assertEqual(auth['allowed_operations'],['terminal80-libproc-complete-build-readonly-no-transport'])
        for key in ('transport_authorized','initialization_authorized','execution_admitted'):
            self.assertIs(auth[key],False)

    def test_old_authority_caps_or_source_closure_cannot_be_relabelled(self):
        _,sources = source_maps()
        changes = (
            ('schema','SPOT_PREFIX_FORWARD_TERMINAL_PREPARATION_AUTHORIZATION_V1'),
            ('scope',str(p.old.C)),
            ('approved_caps',dict(fresh_bytes=67*2**27,source_bytes=518*2**20)),
            ('allowed_operations',['terminal80-complete-build-readonly-no-transport']),
            ('limits',dict(p.LIMITS,threads=2)),('source_closure_sha256','0'*64),
            ('user_statement',' '),('transport_authorized',True),('initialization_authorized',True),
            ('execution_admitted',True))
        for key,new in changes:
            auth = p.authorization_template('Synthetic explicit fixture.',sources); auth[key] = new
            with self.subTest(key=key),self.assertRaises(ValueError): p.validate_authorization(auth,sources)
        auth = p.authorization_template('Synthetic explicit fixture.',sources)
        auth['source_pins'] = copy.deepcopy(sources)
        name = next(iter(auth['source_pins'])); auth['source_pins'][name]['sha256'] = 'f'*64
        auth['source_closure_sha256'] = p.digest(auth['source_pins'])
        with self.assertRaises(ValueError): p.validate_authorization(auth,sources)

    def test_absent_or_partial_authorization_stops_before_qualification_or_publication(self):
        _,sources = source_maps()
        with mock.patch.object(p,'current_sources',return_value=(sources,{})), \
             mock.patch.object(p,'read',side_effect=FileNotFoundError('no new authority')), \
             mock.patch.object(p,'qualification_evidence',side_effect=AssertionError('qualification reached')), \
             mock.patch.object(p,'publish',side_effect=AssertionError('publication reached')):
            with self.assertRaises(FileNotFoundError): p.prepare(operation='build',owner_started=100.)
        auth = p.authorization_template('Synthetic explicit fixture.',sources)
        for key in ('scope','approved_caps','source_pins','source_closure_sha256'):
            bad = copy.deepcopy(auth); bad.pop(key)
            with self.subTest(key=key),self.assertRaises(ValueError): p.validate_authorization(bad,sources)
        with self.assertRaises(ValueError): p.validate_authorization(None,sources)

    def test_passing_resource_proposal_is_never_an_authorization(self):
        result = forecast(old_values())
        self.assertTrue(all(result['gates'].values()))
        with self.assertRaises(ValueError): p.validate_authorization(result)
        _,sources = source_maps()
        auth = p.authorization_template('Synthetic explicit fixture.',sources)
        auth['complete_build_admitted'] = True
        with self.assertRaises(ValueError): p.validate_authorization(auth,sources)


class PreparationShapeTests(unittest.TestCase):
    def fixture(self):
        _,sources = source_maps()
        with mock.patch.object(p,'environment',return_value={'synthetic':'single-thread'}): fields = p.common_fields()
        return dict(schema=p.PREPARATION_SCHEMA,status='PASS_PREPARATION_ONLY',operation='build',
            **fields,source_pins=sources,source_closure_sha256=p.digest(sources),
            source_manifest_sha256='c'*64,
            read_only_host_binding_pending=True,owner_started=100.,
            tool_pins={key:{} for key in p.TOOL_ROLES},
            tool_aliases={key:'/synthetic/'+key for key in p.TOOL_ROLES},
            resource_report_pin={'path':str(p.C/'RESOURCES_BUILD.json.gz')},
            authorization_pin={'path':str(p.C/'RESOURCE_AUTHORIZATION.json.gz')},
            measured={},qualification_manifest_pin={'path':'/synthetic/native/QUALIFICATIONS.json.gz'},
            qualification_pins={},implementation_backup={},monitor_qualification={},
            new_implementation_backup={},candidate_test_qualification={},
            gc_qualification_pin={'path':'/synthetic/gc.json.gz'},
            copy_qualification_pin={'path':'/synthetic/copy.json.gz'},
            installed_libraries_pin={'path':'/synthetic/libraries.json.gz'},
            historical_references={},historical_qualifications_reused=True,
            no_new_cross_path_object_equivalence_claim=True,
            **{key:{'path':'/synthetic/'+key} for key in p.OBSERVER_FIELDS})

    def validate(self,value):
        with mock.patch.object(p,'environment',return_value={'synthetic':'single-thread'}):
            return p.validate_preparation_shape(value)

    def test_positive_scope_has_four_write_roles_five_resource_roles_and_pending_binding(self):
        value = self.fixture(); self.assertIs(self.validate(value),value)
        self.assertEqual(set(value['paths']),{'export','build','candidate','control'})
        self.assertEqual(set(value['resource_paths']),set(value['paths'])|{'backup'})
        self.assertEqual(set(value['source_envelopes']),set(value['paths']))
        self.assertEqual(value['resource_caps'],r.CAPS)
        self.assertTrue(value['read_only_host_binding_pending'])

    def test_old_shape_flags_limits_and_observer_fields_cannot_satisfy_new_scope(self):
        for key,new in (('schema','SPOT_PREFIX_FORWARD_TERMINAL_PREPARATION_V1'),
            ('scope',str(p.old.C)),('control','first-forward-prefix-active-loop'),
            ('owner_started',float('nan')),('operation','probe'),
            ('limits',dict(p.LIMITS,rss_bytes=513*2**20)),
            ('read_only_host_binding_pending',False),('observer_policy',{}),
            ('resource_caps',dict(p.old.CAPS)),('source_envelopes',dict(build=32*2**20))):
            value = self.fixture(); value[key] = new
            with self.subTest(key=key),self.assertRaises(ValueError): self.validate(value)
        for key in p.OBSERVER_FIELDS:
            value = self.fixture(); value.pop(key)
            with self.subTest(key=key),self.assertRaises(ValueError): self.validate(value)

    def test_launch_exact_same_owner_scope_and_no_transport(self):
        prep = self.fixture(); pp = {'path':str(p.C/'PREPARATION_BUILD.json.gz')}
        launch = dict(schema=p.LAUNCH_SCHEMA,operation='build',owner_started=100.,owner_pid=123,
            preparation_pin=pp,limits=dict(p.LIMITS),paths=dict(p.PATHS),transport_started=False,
            environment=prep['environment'],source_closure_sha256=prep['source_closure_sha256'],
            observer_policy=dict(p.OBSERVER_POLICY),**{key:prep[key] for key in p.OBSERVER_FIELDS})
        def check(value):
            with mock.patch.object(p,'environment',return_value=prep['environment']):
                return p.validate_launch(value,operation='build',owner_started=100.,owner_pid=123,preparation_pin=pp)
        self.assertIs(check(launch),launch)
        for key,new in (('schema',p.old.LAUNCH_SCHEMA),('owner_started',101.),('owner_pid',True),
            ('owner_pid',124),('paths',p.old.PATHS),('transport_started',True),
            ('environment',{}),('observer_policy',{}),('limits',dict(p.LIMITS,threads=2))):
            bad = copy.deepcopy(launch); bad[key] = new
            with self.subTest(key=key,new=new),self.assertRaises(ValueError): check(bad)

    def test_only_before_and_after_resource_audits_are_accepted(self):
        self.assertEqual(p.audit_report_path('build','before'),p.C/'RESOURCE_AUDIT_BUILD_BEFORE.json.gz')
        self.assertEqual(p.audit_report_path('build','after'),p.C/'RESOURCE_AUDIT_BUILD_AFTER.json.gz')
        for operation,phase in (('probe','before'),('build','prepare'),('build','during')):
            with self.subTest(operation=operation,phase=phase),self.assertRaises(ValueError):
                p.audit_report_path(operation,phase)


if __name__ == '__main__': unittest.main()
