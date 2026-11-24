"""Pure 203-root conservation, new evidence boundaries and proposal tests."""
import copy
import json
import os
from pathlib import Path
import tempfile
import unittest
from contextlib import ExitStack
from unittest.mock import patch
import a1b2a3_active_plan_resources as m


def fp(path,size=7):
    return dict(path=str(path),size_bytes=size,sha256='a'*64,identity=[1,2,3,1,size,4,5])


def base():
    return dict(root_paths=['/private/tmp/active-plan-old-%03d'%i for i in range(200)],
        values=dict(projected_fresh_bytes=7101055194,projected_source_bytes=348126858,
            projected_history_bytes=54*2**30,projected_free_after_reserves_bytes=60*2**30,
            preserved_output_reserve=128*m.MIB,preserved_offline_pools=512*1024),
        current_open_unlinked_bytes=0,all_existing_reserves_retained=True,
        old_output_reserves_reused=False,old_build_slots_reused=False)


def usage():return dict(control_bytes=0,backup_bytes=0,output_bytes=0)


def sources():
    inherited={str(m.ROOT/('plan-old-%03d.py'%i)):fp(m.ROOT/('plan-old-%03d.py'%i)) for i in range(212)}
    return inherited,{**inherited,**{str(m.ROOT/n):fp(m.ROOT/n) for n in m.NEW_SOURCE_NAMES}}


def budget(elapsed=1):
    return dict(elapsed_seconds=elapsed,peak_rss_bytes=32*m.MIB,wall_cap_seconds=300,
        work_cap_seconds=290,rss_cap_bytes=512*m.MIB,threads=1,finalization_only=False)


class ReserveTests(unittest.TestCase):
    def test_complete_envelopes_and_all_cap_deltas(self):
        b=base();before=copy.deepcopy(b);r=m.forecast(b,usage(),0)
        for key,n in zip(m.FIELDS,(137.5,5.5,265.5,-265.5)):
            self.assertEqual(r['values'][key]-b['values'][key],int(n*m.MIB))
        self.assertEqual(r['role_physical_reserve_bytes'],int(133.5*m.MIB))
        self.assertEqual(r['role_source_reserve_bytes'],int(5.5*m.MIB))
        self.assertEqual(r['additional_source_disk_reserve_bytes'],4*m.MIB)
        self.assertEqual(r['additional_fresh_cap_history_free_reserve_bytes'],128*m.MIB)
        self.assertEqual(r['future_output_reserve_bytes'],128*m.MIB)
        self.assertEqual(r['values']['preserved_output_reserve'],128*m.MIB)
        self.assertEqual(r['values']['preserved_offline_pools'],512*1024)
        self.assertTrue(all(r['gates'].values()));self.assertEqual(b,before)

    def test_draft_pool_is_complete_current_pool_not_future_output(self):
        b=base();r=m.forecast(b,usage(),0,include_future_output=False)
        for key,n in zip(m.FIELDS,(3,3,3,-3)):
            self.assertEqual(r['values'][key]-b['values'][key],n*m.MIB)
        self.assertEqual(r['gate_caps'],m.REFERENCE_CAPS)
        self.assertEqual(r['future_output_reserve_bytes'],0)
        self.assertTrue(r['draft_pool_is_subset_of_complete_new_envelopes'])
        self.assertTrue(all(r['gates'].values()))

    def test_old_caps_cannot_admit_complete_future_execution(self):
        r=m.forecast(base(),usage(),0,proposed_caps=m.REFERENCE_CAPS)
        self.assertFalse(r['gates']['fresh']);self.assertFalse(r['gates']['source'])

    def test_actual_payload_credits_free_once_without_reducing_reserves(self):
        b=base();zero=m.forecast(b,usage(),0);u=usage();u.update(control_bytes=100,backup_bytes=200)
        b['values'][m.FIELDS[3]]-=370
        r=m.forecast(b,u,70)
        for k in m.FIELDS:self.assertEqual(r['values'][k],zero['values'][k])
        self.assertEqual(r['implementation_actual_bytes'],70)

    def test_proposal_never_grants_execution_or_source_authority(self):
        r=m.forecast(base(),usage(),0)
        for k in ('proposed_caps_authorized','execution_admitted','transport_authorized',
                  'old_output_reserves_reused','old_build_slots_reused'):
            self.assertIs(r[k],False)
        self.assertEqual(m.CAPS,dict(fresh_bytes=27*2**28,source_bytes=340*m.MIB))
        self.assertEqual(m.LIMITS['native_seconds'],20)
        self.assertEqual(m.LIMITS['host_seconds'],300)
        self.assertEqual(m.LIMITS['rss_bytes'],512*m.MIB)
        self.assertEqual((m.LIMITS['attempts'],m.LIMITS['retries'],m.LIMITS['threads']),(1,0,1))

    def test_each_old_reservation_flag_is_required(self):
        for key,value in (('all_existing_reserves_retained',False),('old_output_reserves_reused',True),
                          ('old_build_slots_reused',True)):
            b=base();b[key]=value
            with self.subTest(key=key),self.assertRaises(Exception):m.forecast(b,usage(),0)

    def test_strict_source_and_disk_cap_boundaries(self):
        for key,gate in zip(m.FIELDS[:2],('fresh','source')):
            b=base();delta=m.forecast(b,usage(),0)['values'][key]-b['values'][key]
            b['values'][key]=m.CAPS['fresh_bytes' if gate=='fresh' else 'source_bytes']-delta
            self.assertFalse(m.forecast(b,usage(),0)['gates'][gate])

    def test_no_old_cap_reduction_or_invalid_integer(self):
        for key in m.CAPS:
            caps=dict(m.CAPS);caps[key]=m.REFERENCE_CAPS[key]-1
            with self.subTest(key=key),self.assertRaises(Exception):m.forecast(base(),usage(),0,proposed_caps=caps)
        for value in (True,-1,1.5,m.EXTERNAL_SOURCE_BOUND):
            with self.subTest(value=value),self.assertRaises(Exception):m.forecast(base(),usage(),value)

    def test_complete_current_pool_includes_open_unlinked(self):
        b=base();b['current_open_unlinked_bytes']=m.DRAFT_POOL_BOUND-10
        with self.assertRaises(Exception):m.forecast(b,usage(),10,include_future_output=False)

    def test_full_usage_refuses_output_backup_or_extra_fields(self):
        for key,value in (('output_bytes',1),('backup_bytes',m.BACKUP_BOUND),
                          ('control_bytes',m.CONTROL_BOUND),('backup_bytes',True)):
            u=usage();u[key]=value
            with self.subTest(key=key,value=value),self.assertRaises(Exception):m.forecast(base(),u,0)
        u=usage();u['ignored_bytes']=1
        with self.assertRaises(Exception):m.forecast(base(),u,0)


class ClosureTests(unittest.TestCase):
    def test_exact_200_plus_three_roots(self):
        r=m.roots(base()['root_paths']);self.assertEqual(len(r),203)
        self.assertEqual(r[-3:],[str(m.C),str(m.OUT),str(m.BACKUP)])
        for roots in (r[:199],r[:199]+[r[0]],r[:199]+[str(m.C)],r[:199]+[str(m.C.parent)],
                      r[:199]+['relative'],r[:199]+['/tmp/../outside']):
            with self.subTest(roots=roots[-1]),self.assertRaises(Exception):m.roots(roots)

    def test_exact_212_plus_six_source_union(self):
        old,s=sources();self.assertEqual(m.validate_sources(s,old),42)
        self.assertEqual(len(s),218)
        for bad in (dict(old),dict(s,unexpected=fp('/unexpected'))):
            with self.assertRaises(Exception):m.validate_sources(bad,old)
        bad=copy.deepcopy(s);bad[next(iter(old))]['sha256']='b'*64
        with self.assertRaises(Exception):m.validate_sources(bad,old)

    def test_source_identity_path_and_complete_implementation_cap(self):
        old,s=sources();name=str(m.ROOT/m.NEW_SOURCE_NAMES[0])
        bad=copy.deepcopy(s);bad[name]['path']='/outside'
        with self.assertRaises(Exception):m.validate_sources(bad,old)
        bad=copy.deepcopy(s);bad[name]['size_bytes']=m.EXTERNAL_SOURCE_BOUND
        with self.assertRaises(Exception):m.validate_sources(bad,old)

    def test_dynamic_guard_receives_explicit_union_without_hiding_modules(self):
        old,s=sources();anchors={'fixed':True}
        with patch.object(m,'frozen_basis',return_value=(dict(source_pins=old),anchors)), \
             patch.object(m,'pin',side_effect=lambda p,c:s[str(p)]), \
             patch.object(m.previous.execution,'validate_dynamic_sources') as guard:
            got,_=m.current_sources();self.assertEqual(got,s);guard.assert_called_once_with(s)


class BoundaryTests(unittest.TestCase):
    def test_new_role_inventory_refuses_symlink_hardlink_and_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve();(root/'one').write_bytes(b'x')
            self.assertEqual(sum(p['size_bytes'] for p in m.inventory(root,100).values()),1)
            (root/'alias').symlink_to(root/'one')
            with self.assertRaises(Exception):m.inventory(root,100)
            (root/'alias').unlink();os.link(root/'one',root/'second')
            with self.assertRaises(Exception):m.inventory(root,100)
            with self.assertRaises(Exception):m.inventory(root,100,require_absent=True)

    def test_active_role_metadata_detects_same_size_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve();p=root/'payload';p.write_bytes(b'x')
            with patch.object(m.previous,'RESOURCE_PATHS',{'fixture':str(root)}):
                first=m.active_role_snapshot();p.write_bytes(b'y')
                self.assertNotEqual(first,m.active_role_snapshot())

    def test_document_growth_is_charged_and_current_status_may_be_revised(self):
        with tempfile.TemporaryDirectory() as tmp:
            doc=Path(tmp).resolve()/'doc.md';doc.write_bytes(b'old')
            old=m.pin(doc);receipt=dict(doc_pin=old);rp=dict(sha256=m.RETENTION_SHA)
            with patch.object(m,'DOC',doc),patch.object(m,'DOC_BASE_BYTES',3), \
                 patch.object(m,'read',return_value=(receipt,rp)):
                doc.write_bytes(b'old plus');self.assertEqual(m.document_accounting()['growth_bytes'],5)
                doc.write_bytes(b'NEW plus')
                result=m.document_accounting()
                self.assertEqual(result['growth_bytes'],5)
                self.assertTrue(result['old_revision_retained_in_pinned_archive'])
                doc.write_bytes(b'ol')
                with self.assertRaises(Exception):m.document_accounting()

    def test_pool_counts_source_document_backup_pending_and_unlinked(self):
        def inv(path,*args,**kw):
            return {str(path/'data'):fp(path/'data',200)} if path==m.BACKUP else {}
        with patch.object(m,'inventory',side_effect=inv),patch.object(m,'pin',side_effect=lambda p,c:fp(p,10)), \
             patch.object(m,'document_accounting',return_value=dict(growth_bytes=30)):
            got=m.draft_pool_check(40,unlinked_bytes=50)
            self.assertEqual(got['current_bytes'],340);self.assertEqual(got['implementation_bytes'],90)
            with self.assertRaises(Exception):m.draft_pool_check(m.DRAFT_POOL_BOUND-340,unlinked_bytes=50)


class BaselineTests(unittest.TestCase):
    def setUp(self):
        self.old,self.sources=sources();self.anchors={'fixed':True};self.roots=base()['root_paths']
        snapshot={str(i):{'preserved':True} for i in range(195)}
        self.report=dict(phase='prepare',owner_started=10,root_paths=self.roots,
            role_usage={'all':1},retained_resources=dict(root_snapshot=snapshot))
        self.value=dict(schema=m.BASELINE_SCHEMA,status='PASS_FROZEN_200_ROOT_BASELINE',transport_started=False,
            source_pins=self.old,anchors=self.anchors,root_paths=self.roots,clean_report=self.report,
            clean_report_sha256=m.digest(self.report),environment={'host':'same'},budget=budget(),owner_started=10,
            snapshot=dict(old195=snapshot,active5={r:{} for r in m.previous.RESOURCE_PATHS},active_role_usage={'all':1}),
            capture_source_pins={n:p for n,p in self.sources.items() if n not in self.old})
        self.stack=ExitStack();self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.object(m,'frozen_basis',return_value=(dict(source_pins=self.old,root_paths=self.roots),self.anchors)))
        self.stack.enter_context(patch.object(m.previous,'validate_resources'))
        self.stack.enter_context(patch.object(m.previous,'environment',return_value={'host':'same'}))
        self.verify=self.stack.enter_context(patch.object(m,'verify'))

    def test_baseline_verifies_all_six_captured_sources(self):
        m.validate_baseline(self.value)
        self.assertEqual(self.verify.call_count,6)

    def test_missing_extra_or_changed_captured_sources_rejected(self):
        for kind in ('missing','extra','path'):
            v=copy.deepcopy(self.value);p=v['capture_source_pins'];name=next(iter(p))
            if kind=='missing':p.pop(name)
            elif kind=='extra':p['outside']=fp('/outside')
            else:p[name]['path']='/outside'
            with self.subTest(kind=kind),self.assertRaises(Exception):m.validate_baseline(v)
        self.verify.side_effect=ValueError('source changed')
        with self.assertRaises(Exception):m.validate_baseline(self.value)

    def test_clean_old195_snapshot_cannot_be_replaced(self):
        v=copy.deepcopy(self.value);v['snapshot']['old195']['0']={'preserved':False}
        with self.assertRaises(Exception):m.validate_baseline(v)

    def test_full_report_hash_and_host_must_match(self):
        for key,value in (('clean_report_sha256','bad'),('environment',{'host':'other'})):
            v=copy.deepcopy(self.value);v[key]=value
            with self.subTest(key=key),self.assertRaises(Exception):m.validate_baseline(v)

    def terminal_load(self,*,code=0,session=False,owner=10,elapsed=2):
        p=fp(m.BASELINE);end=dict(status=self.value['status'],report_pin=p,owner_started=owner,budget=budget(elapsed))
        row=dict(exit_code=code,output=json.dumps(end))
        if session:row['session_id']=1
        tool=dict(calls=[row]);tp=fp(m.BASELINE_TOOL)
        with patch.object(m,'read',side_effect=[(self.value,p),(tool,tp)]):return m.load_baseline()

    def test_actual_terminal_requires_exact_integer_exit_and_closed_session(self):
        self.assertEqual(self.terminal_load()[0],self.value)
        for kw in (dict(code=False),dict(code=1),dict(session=True),dict(owner=11),dict(elapsed=.5)):
            with self.subTest(kw=kw),self.assertRaises(Exception):self.terminal_load(**kw)


if __name__=='__main__':unittest.main()
