"""Pure accounting and boundary tests; no process probe, build or transport."""
import copy
import json
import os
from pathlib import Path
import tempfile
import unittest
from contextlib import ExitStack
from unittest.mock import patch
import a1b2a3_active_execution_resources as m


def fp(path,size=7):
    return dict(path=str(path),size_bytes=size,sha256='a'*64,identity=[1,2,3,1,size,4,5])


def old_roots():
    return ['/private/tmp/active-exec-old-%03d'%i for i in range(200)]+[str(m.previous.C),str(m.OUT),str(m.previous.BACKUP)]


def values():
    return dict(projected_fresh_bytes=7245234394,projected_source_bytes=353894026,
        projected_history_bytes=54*2**30,projected_free_after_reserves_bytes=60*2**30,
        preserved_output_reserve=128*m.MIB,preserved_old_draft_pools=3584*1024)


def base():
    return dict(root_paths=old_roots(),values=values(),baseline_forecast=dict(values=values(),
        gates=dict(fresh=True,source=True,history=True,free=True,output=True,control=True)),
        all_existing_reserves_retained=True,old_build_slots_reused=False,old_output_reserves_reused=False)


def forecast(b=None,**kw):
    args=dict(control_bytes=0,backup_bytes=0,output_bytes=0,implementation_bytes=0,phase='before-output');args.update(kw)
    return m.forecast(base() if b is None else b,**args)


def sources():
    old={str(m.ROOT/('execution-old-%03d.py'%i)):fp(m.ROOT/('execution-old-%03d.py'%i)) for i in range(218)}
    return old,{**old,**{str(m.ROOT/n):fp(m.ROOT/n) for n in m.NEW_SOURCE_NAMES}}


def budget(elapsed=1):
    return dict(elapsed_seconds=elapsed,peak_rss_bytes=32*m.MIB,wall_cap_seconds=300,
        work_cap_seconds=290,rss_cap_bytes=512*m.MIB,threads=1,finalization_only=False)


class AccountingTests(unittest.TestCase):
    def test_full_envelopes_and_both_cap_deltas(self):
        b=base();before=copy.deepcopy(b);r=forecast(b)
        for key,n in zip(m.FIELDS,(13.5,5.5,141.5,-141.5)):
            self.assertEqual(r['values'][key]-b['values'][key],int(n*m.MIB))
        self.assertEqual(r['values']['projected_fresh_bytes'],7259390170)
        self.assertEqual(r['values']['projected_source_bytes'],359661194)
        self.assertEqual(r['values']['preserved_output_reserve'],128*m.MIB)
        self.assertEqual(r['values']['preserved_old_draft_pools'],3584*1024)
        self.assertTrue(all(r['gates'].values()));self.assertEqual(b,before)
        self.assertEqual(r['values']['execution_added_future_output_bytes'],0)

    def test_new_implementation_not_subtracted_from_full_envelope(self):
        zero=forecast();r=forecast(implementation_bytes=100000)
        for k in m.FIELDS[:3]:self.assertEqual(r['values'][k],zero['values'][k])
        self.assertEqual(r['values'][m.FIELDS[3]]-zero['values'][m.FIELDS[3]],100000)
        self.assertTrue(r['external_implementation_excluded_from_frozen_union'])

    def test_materialized_control_backup_source_credit_free_once(self):
        b=base();zero=forecast(b);b['values'][m.FIELDS[3]]-=350
        r=forecast(b,control_bytes=100,backup_bytes=200,implementation_bytes=50)
        for k in m.FIELDS:self.assertEqual(r['values'][k],zero['values'][k])

    def test_output_materialization_does_not_add_second_output_reserve(self):
        zero=forecast();r=forecast(output_bytes=27*m.MIB,phase='staged-inputs')
        for k in m.FIELDS:self.assertEqual(r['values'][k],zero['values'][k])
        self.assertEqual(r['values']['new_output_remaining_bytes'],101*m.MIB)
        self.assertEqual(r['additional_future_output_bytes'],0)

    def test_complete_old_caps_block_without_rejecting_measured_proposal(self):
        r=forecast(proposed_caps=m.REFERENCE_CAPS)
        self.assertFalse(r['gates']['fresh']);self.assertFalse(r['gates']['source'])
        self.assertIn('fresh',r['budget_blocks']);self.assertFalse(r['proposed_caps_authorized'])
        self.assertFalse(r['execution_admitted']);self.assertFalse(r['transport_authorized'])

    def test_exact_reference_or_invalid_caps_refused(self):
        for key in m.CAPS:
            caps=dict(m.CAPS);caps[key]=m.REFERENCE_CAPS[key]-1
            with self.subTest(key=key),self.assertRaises(Exception):forecast(proposed_caps=caps)
        with self.assertRaises(Exception):m.exact_caps(True,m.CAPS['source_bytes'])
        with self.assertRaises(Exception):m.exact_caps(m.REFERENCE_CAPS['fresh_bytes'],m.CAPS['source_bytes'])

    def test_every_historical_reservation_flag_required(self):
        for key,value in (('all_existing_reserves_retained',False),('old_build_slots_reused',True),('old_output_reserves_reused',True)):
            b=base();b[key]=value
            with self.subTest(key=key),self.assertRaises(Exception):forecast(b)

    def test_strict_full_and_per_role_bounds(self):
        for kw in (dict(control_bytes=m.CONTROL_BOUND),dict(backup_bytes=m.BACKUP_BOUND),dict(output_bytes=m.OUTPUT_BOUND),
                   dict(implementation_bytes=m.EXTERNAL_SOURCE_BOUND),dict(output_bytes=1),dict(control_bytes=True),
                   dict(backup_bytes=-1),dict(implementation_bytes=1.2)):
            with self.subTest(kw=kw),self.assertRaises(Exception):forecast(**kw)
        for key,gate,cap in ((m.FIELDS[0],'fresh',m.CAPS['fresh_bytes']),(m.FIELDS[1],'source',m.CAPS['source_bytes'])):
            b=base();delta=forecast(b)['values'][key]-b['values'][key];b['values'][key]=cap-delta
            self.assertFalse(forecast(b)['gates'][gate])

    def test_original_control_and_output_gate_must_survive(self):
        for key in ('control','output'):
            b=base();b['baseline_forecast']['gates'][key]=False
            self.assertFalse(forecast(b)['gates'][key])

    def test_resource_policy_preserves_original_limits(self):
        p=m.policy(m.CAPS)
        self.assertEqual((p['charged_root_count'],p['inherited_root_count'],p['immutable_root_count']),(205,203,202))
        self.assertEqual((p['native_seconds'],p['host_seconds'],p['rss_bytes'],p['threads'],p['attempts'],p['retries']),
                         (20,300,512*m.MIB,1,1,0))
        self.assertEqual(p['execution_added_output_reserve_bytes'],0)
        self.assertEqual(p['final_receipt_reserve_bytes'],512*1024)
        self.assertFalse(p['resource_authorization_checked']);self.assertFalse(p['new_transport_authorization_checked'])


class ClosureTests(unittest.TestCase):
    def test_203_plus_two_disjoint_roots(self):
        self.assertEqual(m.roots(old_roots())[-2:],[str(m.C),str(m.BACKUP)])
        for roots in (old_roots()[:-1],old_roots()[:-1]+[old_roots()[0]],old_roots()[:-1]+[str(m.C)],
                      old_roots()[:-3]+[str(m.previous.C),str(m.OUT),str(m.C.parent)]):
            with self.subTest(last=roots[-1]),self.assertRaises(Exception):m.roots(roots)

    def test_exact_218_plus_eight_sources(self):
        old,s=sources();self.assertEqual(len(s),226);self.assertEqual(m.validate_sources(s,old),56)
        for bad in (old,dict(s,extra=fp('/unexpected'))):
            with self.assertRaises(Exception):m.validate_sources(bad,old)
        bad=copy.deepcopy(s);bad[next(iter(old))]['sha256']='b'*64
        with self.assertRaises(Exception):m.validate_sources(bad,old)

    def test_path_size_and_hidden_extension_refused(self):
        old,s=sources();name=str(m.ROOT/m.NEW_SOURCE_NAMES[0])
        for key,value in (('path','/outside'),('size_bytes',m.EXTERNAL_SOURCE_BOUND)):
            bad=copy.deepcopy(s);bad[name][key]=value
            with self.subTest(key=key),self.assertRaises(Exception):m.validate_sources(bad,old)
        with self.assertRaises(Exception):m.required_sources([m.ROOT/'outside.py'])

    def test_current_sources_does_not_need_captured_baseline(self):
        old,s=sources()
        with patch.object(m,'frozen_basis',return_value=dict(sources=old)),patch.object(m,'pin',side_effect=lambda p,c:s[str(p)]), \
             patch.object(m.previous.previous.execution,'validate_dynamic_sources') as guard,patch.object(m,'load_baseline') as baseline:
            self.assertEqual(m.current_sources(),s);guard.assert_called_once_with(s);baseline.assert_not_called()


class LiveAccountingTests(unittest.TestCase):
    def report(self):
        return dict(schema=m.SCHEMA,values=forecast(control_bytes=100,backup_bytes=200)['values'],
                    filesystem_free_bytes=10000,baseline_open_unlinked_bytes=30)

    def test_live_free_credits_only_actual_growth_and_fd_delta(self):
        report=self.report();r=m.light_usage(report,output_bytes=1000,control_bytes=150,backup_bytes=220,
            filesystem_free_bytes=8930,open_unlinked_bytes=40,log_bytes=10)
        self.assertEqual(r['values'][m.FIELDS[3]],report['values'][m.FIELDS[3]])
        self.assertEqual(r['values'][m.FIELDS[0]],report['values'][m.FIELDS[0]]+10)
        self.assertFalse(r['historical_roots_rescanned']);self.assertFalse(r['source_pins_checked_here'])

    def test_live_log_and_backup_limits(self):
        for kw,gate in ((dict(log_bytes=m.LOG_BOUND),'log'),(dict(backup_bytes=m.BACKUP_BOUND),'control')):
            args=dict(output_bytes=0,control_bytes=100,backup_bytes=200,filesystem_free_bytes=10000,
                      open_unlinked_bytes=30,log_bytes=0);args.update(kw)
            self.assertFalse(m.light_usage(self.report(),**args)['gates'][gate])

    def test_full_ledger_output_free_credit_once(self):
        old,s=sources();report=dict(retained_resources=dict(current_free_bytes=10000,current_open_unlinked_bytes=0),
                                  execution_forecast=base()['baseline_forecast'])
        baseline=dict(source_pins=old,capture_source_pins={n:p for n,p in s.items() if n not in old},
            snapshot={'fixed':True},clean_report=report,root_paths=old_roots())
        with patch.object(m,'load_baseline',return_value=(baseline,fp('/baseline'),fp('/tool'))), \
             patch.object(m,'retained_snapshot',return_value={'fixed':True}), \
             patch.object(m.shutil,'disk_usage',return_value=type('Disk',(),{'free':9000})()), \
             patch.object(m,'owned_open_unlinked',return_value={'bytes':0}):
            got=m.retained_ledger(s,1000)
            self.assertEqual(got['values'],report['execution_forecast']['values'])


class FilesystemTests(unittest.TestCase):
    def test_new_artifacts_reject_links_and_special_scope(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve();(root/'one').write_bytes(b'x')
            self.assertEqual(m.tree_bytes(root),1);(root/'link').symlink_to(root/'one')
            with self.assertRaises(Exception):m.tree_bytes(root)
            (root/'link').unlink();os.link(root/'one',root/'second')
            with self.assertRaises(Exception):m.tree_bytes(root)

    def test_exact_eleven_staged_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp).resolve();context=out/'context';context.mkdir();original={}
            for i in range(10):
                p=context/('input%d'%i);p.write_bytes(bytes([i]));original[str(i)]=m.pin(p)
            deck=context/'axial.deck';deck.write_bytes(b'deck');dp=m.pin(deck)
            basis=dict(plan=dict(evidence=dict(original_input_pins=original,deck_pin=dp)))
            with patch.object(m,'OUT',out),patch.object(m,'CONTEXT',context):
                rows={str(p):m.pin(p) for p in context.iterdir()};m.validate_stage(rows,basis)
                bad=copy.deepcopy(rows);bad[str(deck)]['sha256']='f'*64
                with self.assertRaises(Exception):m.validate_stage(bad,basis)
                (context/'extra').write_bytes(b'x')
                with self.assertRaises(Exception):m.validate_stage(rows,basis)

    def test_doc_updates_preserve_all_old_allocation(self):
        with tempfile.TemporaryDirectory() as tmp:
            doc=Path(tmp).resolve()/'doc.md';doc.write_bytes(b'old');old=m.pin(doc)
            receipt=dict(doc_pin=old)
            with patch.object(m,'DOC',doc),patch.object(m,'DOC_BASE_BYTES',3),patch.object(m,'DOC_BASE_SHA',old['sha256']), \
                 patch.object(m,'read',return_value=(receipt,dict(sha256=m.RETENTION_SHA))):
                doc.write_bytes(b'new plus');r=m.document_accounting();self.assertEqual(r['growth_bytes'],5)
                self.assertTrue(r['old_revision_retained_in_pinned_archive'])
                doc.write_bytes(b'no')
                with self.assertRaises(Exception):m.document_accounting()

    def test_draft_counts_new_code_doc_fixture_backup_fd_and_pending(self):
        def inv(path):return {str(path/'data'):fp(path/'data',50 if path==m.C else 200)}
        final=dict(plan_result=dict(resource_report=dict(execution_forecast=dict(values=values()))))
        with patch.object(m,'output_phase'),patch.object(m,'control_inventory',side_effect=lambda c:inv(m.C)), \
             patch.object(m,'backup_inventory',side_effect=lambda c:inv(m.BACKUP)), \
             patch.object(m,'pin',side_effect=lambda p,c:fp(p,10)), \
             patch.object(m,'document_accounting',return_value=dict(growth_bytes=30)), \
             patch.object(m,'read',return_value=(final,dict(sha256=m.FINAL_SHA))):
            r=m.draft_pool_check(20,unlinked_bytes=40)
            self.assertEqual(r['current_bytes'],400);self.assertTrue(all(r['reference_gates'].values()))
            with self.assertRaises(Exception):m.draft_pool_check(m.DRAFT_POOL_BOUND-400,unlinked_bytes=40)


class BaselineTests(unittest.TestCase):
    def setUp(self):
        self.old,self.sources=sources();self.evidence={'formal':fp(m.PLAN)}
        self.snapshot=dict(old200={'all':'retained'},formal_roles=dict(control=dict(files={}),backup=dict(files={})),
                           immutable_root_count=202,mutable_reserved_output=str(m.OUT))
        self.report=dict(owner_started=10,retained_resources=dict(root_snapshot={'all':'retained'}),control_inventory={},backup_inventory={})
        self.value=dict(schema=m.BASELINE_SCHEMA,status=m.BASELINE_STATUS,transport_started=False,source_pins=self.old,
            root_paths=old_roots(),evidence_pins=self.evidence,clean_report=self.report,clean_report_sha256=m.digest(self.report),
            snapshot=self.snapshot,capture_source_pins={n:p for n,p in self.sources.items() if n not in self.old},
            environment={'host':'fixed'},budget=budget(),owner_started=10)
        self.stack=ExitStack();self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.object(m,'frozen_basis',return_value=dict(sources=self.old,root_paths=old_roots(),evidence_pins=self.evidence)))
        self.stack.enter_context(patch.object(m,'historical_report',side_effect=lambda r,b,c:r))
        self.stack.enter_context(patch.object(m.previous.previous,'environment',return_value={'host':'fixed'}))
        self.verify=self.stack.enter_context(patch.object(m,'verify'))

    def test_captured_eight_sources_all_verified(self):
        m.validate_baseline(self.value);self.assertEqual(self.verify.call_count,8)

    def test_missing_captured_source_or_wrong_snapshot_refused(self):
        v=copy.deepcopy(self.value);v['capture_source_pins'].pop(next(iter(v['capture_source_pins'])))
        with self.assertRaises(Exception):m.validate_baseline(v)
        for key,value in (('immutable_root_count',203),('mutable_reserved_output','/outside')):
            v=copy.deepcopy(self.value);v['snapshot'][key]=value
            with self.subTest(key=key),self.assertRaises(Exception):m.validate_baseline(v)
        self.verify.side_effect=ValueError('source changed')
        with self.assertRaises(Exception):m.validate_baseline(self.value)

    def terminal(self,*,code=0,session=False,owner=10,elapsed=2,extra=False):
        bp=fp(m.BASELINE);end=dict(status=m.BASELINE_STATUS,report_pin=bp,owner_started=owner,budget=budget(elapsed))
        row=dict(exit_code=code,output=('{}\n' if extra else '')+json.dumps(end))
        if session:row['session_id']=1
        with patch.object(m,'read',side_effect=[(self.value,bp),(dict(calls=[row]),fp(m.BASELINE_TOOL))]):return m.load_baseline()

    def test_actual_terminal_owner_integer_exit_and_publication_budget(self):
        self.assertEqual(self.terminal()[0],self.value)
        for kw in (dict(code=False),dict(code=1),dict(session=True),dict(owner=11),dict(elapsed=.5),dict(extra=True)):
            with self.subTest(kw=kw),self.assertRaises(Exception):self.terminal(**kw)


if __name__=='__main__':unittest.main()
