"""Small pure fixtures for the conserved gate execution-preparation ledger."""
import copy
import json
import os
from pathlib import Path
import tempfile
import unittest
from contextlib import ExitStack
from unittest.mock import patch
import a1b2a3_gate_execution_resources as m


def fp(path,size=7):
    return dict(path=str(path),size_bytes=size,sha256='a'*64,identity=[1,2,3,1,size,4,5])


def old_roots():
    return ['/private/tmp/gate-execution-old-%03d'%i for i in range(210)]+[
        str(m.previous.C),str(m.OUT),str(m.previous.BACKUP)]


def values():
    return dict(projected_fresh_bytes=8184758490,projected_source_bytes=450363018,
        projected_history_bytes=54988301057,projected_free_after_reserves_bytes=60*2**30,
        preserved_output_reserve=128*m.MIB,preserved_preparation_physical=16*m.MIB)


def base():
    return dict(root_paths=old_roots(),values=values(),current_open_unlinked_bytes=0,
        baseline_forecast=dict(values=values(),gates=dict(fresh=True,source=True,history=True,
        free=True,output=True,control=True,backup=True)),all_existing_reserves_retained=True,
        old_build_slots_reused=False,old_output_reserves_reused=False)


def forecast(b=None,**kw):
    args=dict(control_bytes=0,backup_bytes=0,output_bytes=0,implementation_bytes=0,phase='before-output')
    args.update(kw);return m.forecast(base() if b is None else b,**args)


def sources():
    old={str(m.ROOT/('old-gate-%03d.py'%i)):fp(m.ROOT/('old-gate-%03d.py'%i)) for i in range(252)}
    old[str(m.ROOT/'old-gate-kernel.f90')]=fp(m.ROOT/'old-gate-kernel.f90')
    return old,{**old,**{str(m.ROOT/n):fp(m.ROOT/n) for n in m.NEW_SOURCE_NAMES}}


def budget(elapsed=1):
    return dict(elapsed_seconds=elapsed,peak_rss_bytes=32*m.MIB,wall_cap_seconds=300,
        work_cap_seconds=290,rss_cap_bytes=512*m.MIB,threads=1,finalization_only=False)


class AccountingTests(unittest.TestCase):
    def test_exact_complete_forecast_and_cap_deltas(self):
        b=base();before=copy.deepcopy(b);r=forecast(b)
        for key,n in zip(m.FIELDS,(11.5,5.5,27.5,-27.5)):
            self.assertEqual(r['values'][key]-b['values'][key],int(n*m.MIB))
        self.assertEqual([r['values'][k] for k in m.FIELDS[:3]],
                         [8196817114,456130186,55017136897])
        self.assertEqual(m.CAPS['fresh_bytes']-r['values'][m.FIELDS[0]],7241510)
        self.assertEqual(m.CAPS['source_bytes']-r['values'][m.FIELDS[1]],1048950)
        self.assertEqual(r['values']['preserved_output_reserve'],128*m.MIB)
        self.assertEqual(r['values']['preserved_preparation_physical'],16*m.MIB)
        self.assertEqual(b,before);self.assertTrue(all(r['gates'].values()))

    def test_existing_output_reserve_never_added_or_refunded(self):
        zero=forecast();r=forecast(output_bytes=35*m.MIB,phase='staged-inputs')
        for key in m.FIELDS:self.assertEqual(r['values'][key],zero['values'][key])
        self.assertEqual(r['additional_future_output_bytes'],0)
        self.assertEqual(r['values']['execution_added_future_output_bytes'],0)
        self.assertEqual(r['values']['new_output_remaining_bytes'],93*m.MIB)

    def test_materialized_new_roles_and_source_credit_free_once(self):
        b=base();zero=forecast(b);b['values'][m.FIELDS[3]]-=350
        result=forecast(b,control_bytes=100,backup_bytes=200,implementation_bytes=50)
        for key in m.FIELDS:self.assertEqual(result['values'][key],zero['values'][key])

    def test_actual_implementation_cannot_refund_reserved_source(self):
        a=forecast();b=forecast(implementation_bytes=100000)
        for key in m.FIELDS[:3]:self.assertEqual(a['values'][key],b['values'][key])
        self.assertEqual(b['values'][m.FIELDS[3]]-a['values'][m.FIELDS[3]],100000)

    def test_exact_authorized_caps_only(self):
        for key in m.CAPS:
            for change in (-1,1):
                caps=dict(m.CAPS);caps[key]+=change
                with self.subTest(key=key,change=change),self.assertRaises(Exception):forecast(proposed_caps=caps)
        with self.assertRaises(Exception):forecast(proposed_caps=m.REFERENCE_CAPS)
        with self.assertRaises(Exception):m.exact_caps(True,m.CAPS['source_bytes'])

    def test_all_old_reservation_flags_are_required(self):
        for key,value in (('all_existing_reserves_retained',False),('old_build_slots_reused',True),('old_output_reserves_reused',True)):
            b=base();b[key]=value
            with self.subTest(key=key),self.assertRaises(Exception):forecast(b)

    def test_strict_roles_fd_source_and_resource_caps(self):
        for kw in (dict(control_bytes=m.CONTROL_BOUND),dict(backup_bytes=m.BACKUP_BOUND),
                   dict(output_bytes=m.OUTPUT_BOUND),dict(implementation_bytes=m.EXTERNAL_SOURCE_BOUND),
                   dict(output_bytes=1),dict(control_bytes=True),dict(backup_bytes=-1)):
            with self.subTest(kw=kw),self.assertRaises(Exception):forecast(**kw)
        b=base();b['current_open_unlinked_bytes']=m.EXTERNAL_SOURCE_BOUND-1
        with self.assertRaises(Exception):forecast(b,implementation_bytes=1)
        for key,gate in ((m.FIELDS[0],'fresh'),(m.FIELDS[1],'source')):
            b=base();delta=forecast(b)['values'][key]-b['values'][key]
            b['values'][key]=m.CAPS[gate+'_bytes']-delta
            self.assertFalse(forecast(b)['gates'][gate])

    def test_old_output_control_gates_and_readonly_policy(self):
        for key in ('output','control'):
            b=base();b['baseline_forecast']['gates'][key]=False
            self.assertFalse(forecast(b)['gates'][key])
        p=m.policy(m.CAPS)
        self.assertEqual((p['charged_root_count'],p['inherited_root_count'],p['immutable_root_count']),(215,213,212))
        self.assertEqual((p['native_seconds'],p['host_seconds'],p['rss_bytes'],p['threads'],p['attempts'],p['retries']),
                         (20,300,512*m.MIB,1,1,0))
        self.assertEqual(p['execution_added_output_reserve_bytes'],0)
        self.assertEqual(p['final_receipt_reserve_bytes'],512*1024)
        self.assertFalse(p['resource_authorization_checked']);self.assertFalse(p['new_transport_authorization_checked'])


class ClosureTests(unittest.TestCase):
    def test_exact_213_plus_two_nonoverlapping_roots(self):
        self.assertEqual(len(m.roots(old_roots())),215)
        for roots in (old_roots()[:-1],old_roots()[:-1]+[old_roots()[0]],
                      old_roots()[:-1]+[str(m.C)],old_roots()[:-3]+[str(m.previous.C),str(m.OUT),str(m.C.parent)]):
            with self.subTest(last=roots[-1]),self.assertRaises(Exception):m.roots(roots)

    def test_exact_mixed253_plus_eight_python_sources(self):
        old,s=sources()
        with patch.object(m,'SOURCE_SHA',m.digest(old)):
            self.assertEqual(len(s),261);self.assertEqual(m.validate_sources(s,old),56)
            for bad in (old,dict(s,extra=fp('/unexpected'))):
                with self.assertRaises(Exception):m.validate_sources(bad,old)
            bad=copy.deepcopy(s);bad[next(iter(old))]['sha256']='b'*64
            with self.assertRaises(Exception):m.validate_sources(bad,old)

    def test_new_path_size_or_hidden_source_refused(self):
        old,s=sources();name=str(m.ROOT/m.NEW_SOURCE_NAMES[0])
        with patch.object(m,'SOURCE_SHA',m.digest(old)):
            for key,value in (('path','/outside'),('size_bytes',m.EXTERNAL_SOURCE_BOUND)):
                bad=copy.deepcopy(s);bad[name][key]=value
                with self.subTest(key=key),self.assertRaises(Exception):m.validate_sources(bad,old)
        with self.assertRaises(Exception):m.required_sources([m.ROOT/'outside.py'])
        unexpected=type('Module',(),{'__file__':str(m.ROOT/'unlisted.py')})()
        with self.assertRaises(Exception):m.previous.dynamic_sources(s,modules=[unexpected])

    def test_current_sources_explicit_without_capture(self):
        old,s=sources()
        with patch.object(m,'SOURCE_SHA',m.digest(old)),patch.object(m,'frozen_basis',return_value=(dict(sources=old),{})), \
             patch.object(m,'pin',side_effect=lambda p,c:s[str(p)]),patch.object(m.previous,'dynamic_sources') as guard, \
             patch.object(m,'load_baseline') as baseline:
            self.assertEqual(m.current_sources(),s);guard.assert_called_once_with(s);baseline.assert_not_called()


class LiveTests(unittest.TestCase):
    def report(self):
        return dict(schema=m.SCHEMA,values=forecast(control_bytes=100,backup_bytes=200)['values'],
                    filesystem_free_bytes=10000,baseline_open_unlinked_bytes=30)

    def test_actual_output_control_backup_and_fd_change_once(self):
        old=self.report();r=m.light_usage(old,output_bytes=1000,control_bytes=150,backup_bytes=220,
            filesystem_free_bytes=8930,open_unlinked_bytes=40,log_bytes=10)
        self.assertEqual(r['values'][m.FIELDS[3]],old['values'][m.FIELDS[3]])
        self.assertEqual(r['values'][m.FIELDS[0]],old['values'][m.FIELDS[0]]+10)
        self.assertFalse(r['historical_roots_rescanned']);self.assertFalse(r['source_pins_checked_here'])

    def test_live_log_backup_and_unknown_fd_gates(self):
        for kw,gate in ((dict(log_bytes=m.LOG_BOUND),'log'),(dict(backup_bytes=m.BACKUP_BOUND),'control'),
                        (dict(open_unlinked_bytes=m.EXTERNAL_SOURCE_BOUND),'source')):
            args=dict(output_bytes=0,control_bytes=100,backup_bytes=200,filesystem_free_bytes=10000,
                      open_unlinked_bytes=30,log_bytes=0);args.update(kw)
            self.assertFalse(m.light_usage(self.report(),**args)['gates'][gate])

    def test_retained_ledger_materializes_output_once(self):
        old,s=sources();report=dict(retained_resources=dict(current_free_bytes=10000,current_open_unlinked_bytes=0),
                                  execution_forecast=base()['baseline_forecast'])
        baseline=dict(source_pins=old,capture_source_pins={n:p for n,p in s.items() if n not in old},
            snapshot={'fixed':True},clean_report=report,root_paths=old_roots())
        with patch.object(m,'SOURCE_SHA',m.digest(old)),patch.object(m,'load_baseline',return_value=(baseline,fp('/baseline'),fp('/tool'))), \
             patch.object(m,'retained_snapshot',return_value={'fixed':True}), \
             patch.object(m.shutil,'disk_usage',return_value=type('Disk',(),{'free':9000})()), \
             patch.object(m,'owned_open_unlinked',return_value={'bytes':0}):
            got=m.retained_ledger(s,1000);self.assertEqual(got['values'],report['execution_forecast']['values'])
            with patch.object(m,'retained_snapshot',return_value={'changed':True}),self.assertRaises(Exception):m.retained_ledger(s,1000)


class PreparationPoolTests(unittest.TestCase):
    def pool(self,*,control=50,backup=200,source=10,doc=30,extra=20,unlinked=40):
        clean=dict(root_paths=old_roots(),execution_forecast=base()['baseline_forecast'],budget=budget(),
                   retained_resources=dict(current_open_unlinked_bytes=0,current_free_bytes=60*2**30))
        rp=dict(fp(m.CLEAN_REPORT),sha256=m.CLEAN_SHA);tp=dict(fp(m.CLEAN_TOOL),sha256=m.CLEAN_TOOL_SHA)
        end=dict(status=m.CLEAN_STATUS,report_pin=rp,source_count=253,root_count=213,budget=budget(2))
        with patch.object(m,'resource_authorization',return_value=fp(m.C/'RESOURCE_AUTHORIZATION.json.gz')), \
             patch.object(m,'control_inventory',return_value={str(m.C/'file'):fp(m.C/'file',control)}), \
             patch.object(m,'backup_inventory',return_value={str(m.BACKUP/'file'):fp(m.BACKUP/'file',backup)}), \
             patch.object(m,'pin',side_effect=lambda p,c:fp(p,source)),patch.object(m,'document_accounting',return_value=dict(growth_bytes=doc)), \
             patch.object(m,'clean_evidence',return_value=(clean,rp,{},tp)),patch.object(m,'closed_terminal',return_value=end), \
             patch.object(m,'tree_bytes',return_value=0),patch.object(m.os.path,'lexists',return_value=False), \
             patch.object(m.shutil,'disk_usage',return_value=type('Disk',(),{'free':60*2**30})()):
            return m.draft_pool_check(extra,unlinked_bytes=unlinked)

    def test_full_authorized_pool_counts_all_current_bytes(self):
        result=self.pool();self.assertEqual(result['current_bytes'],400)
        self.assertEqual(result['full_pool_bytes'],int(5.5*m.MIB))
        self.assertEqual(result['forecast']['values'][m.FIELDS[0]],8196817154)
        self.assertTrue(all(result['forecast']['gates'].values()))

    def test_fixture_cannot_borrow_backup_or_final_control_slot(self):
        with self.assertRaises(Exception):self.pool(control=m.NORMAL_CONTROL_LIMIT_BYTES-60)
        with self.assertRaises(Exception):self.pool(source=m.EXTERNAL_SOURCE_BOUND//8)
        with self.assertRaises(Exception):self.pool(unlinked=m.EXTERNAL_SOURCE_BOUND)
        with self.assertRaises(Exception):self.pool(backup=m.BACKUP_BOUND)

    def test_live_pool_uses_frozen_origin_and_current_owned_measurement(self):
        snapshot=self.pool(extra=0);measured={k:snapshot[k] for k in ('current_bytes','pending_bytes','full_pool_bytes',
            'source_bytes','document_growth_bytes','implementation_bytes','control_bytes','backup_bytes','open_unlinked_bytes',
            'authorization_pin','filesystem_free_bytes','output_bytes')}
        measured['control_bytes']+=11;measured['filesystem_free_bytes']-=11;measured['current_bytes']+=11
        with patch.object(m,'_pool_measure',return_value=measured),patch.object(m,'clean_evidence') as clean, \
             patch.object(m.os.path,'lexists',return_value=False):
            result=m.pool_live_check(snapshot);self.assertEqual(result['current_bytes'],snapshot['current_bytes']+11)
            self.assertEqual(result['forecast']['values'],snapshot['forecast']['values']|{
                'admission_control_current_bytes':61,'new_control_actual_bytes':61,
                'new_control_remaining_bytes':m.CONTROL_BOUND-61,'admission_control_remaining_bytes':m.CONTROL_BOUND-61})
            clean.assert_not_called()
            measured['authorization_pin']=fp('/changed')
            with self.assertRaises(Exception):m.pool_live_check(snapshot)

    def test_exact_resource_authorization_required_before_capture_or_publish(self):
        auth=dict(schema='SPOT_GATE_EXECUTION_RESOURCE_AUTHORIZATION_V1',scope=str(m.C),approved_caps=dict(m.CAPS),
                  unchanged_limits=dict(m.LIMITS),user_statement='Approved: execution preparation only',transport_authorized=False)
        with patch.object(m,'read',return_value=(auth,fp(m.C/'RESOURCE_AUTHORIZATION.json.gz'))):m.resource_authorization()
        for key,value in (('scope',str(m.previous.C)),('approved_caps',m.REFERENCE_CAPS),('transport_authorized',True),('user_statement','')):
            bad=dict(auth);bad[key]=value
            with self.subTest(key=key),patch.object(m,'read',return_value=(bad,fp('/auth'))),self.assertRaises(Exception):m.resource_authorization()
        with patch.object(m,'resource_authorization',side_effect=ValueError('no authority')),self.assertRaises(ValueError):m.draft_pool_check()


class SmallFileTests(unittest.TestCase):
    def test_linked_new_evidence_refused_and_cleaned_within_fixture(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve();(root/'one').write_bytes(b'x')
            self.assertEqual(m.tree_bytes(root),1)
            try:
                (root/'link').symlink_to(root/'one')
                with self.assertRaises(Exception):m.tree_bytes(root)
            finally:(root/'link').unlink(missing_ok=True)
            try:
                os.link(root/'one',root/'second')
                with self.assertRaises(Exception):m.tree_bytes(root)
            finally:(root/'second').unlink(missing_ok=True)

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

    def test_document_growth_keeps_all_old_allocation(self):
        with tempfile.TemporaryDirectory() as tmp:
            doc=Path(tmp).resolve()/'doc.md';doc.write_bytes(b'old');old=m.pin(doc)
            with patch.object(m,'DOC',doc),patch.object(m,'DOC_BASE_BYTES',3),patch.object(m,'DOC_BASE_SHA',old['sha256']), \
                 patch.object(m,'read',return_value=(dict(current_document_pin=old),dict(sha256=m.RETENTION_SHA))):
                doc.write_bytes(b'new plus');r=m.document_accounting();self.assertEqual(r['growth_bytes'],5)
                self.assertTrue(r['old_revision_retained_in_pinned_archive'])
                doc.write_bytes(b'no')
                with self.assertRaises(Exception):m.document_accounting()

    def test_atomic_exclusive_flat_publish(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            with patch.object(m,'C',root),patch.object(m,'draft_pool_check') as gate:
                result=m.publish('small.json.gz',dict(test=True));self.assertEqual(m.read(root/'small.json.gz')[0],dict(test=True))
                self.assertEqual(result['path'],str(root/'small.json.gz'));self.assertEqual(gate.call_count,2)
                self.assertFalse(any(p.name.endswith('.pending') for p in root.iterdir()))
                with self.assertRaises(Exception):m.publish('small.json.gz',{})
                with self.assertRaises(Exception):m.publish('../outside.json.gz',{})


class BaselineTests(unittest.TestCase):
    def setUp(self):
        self.old,self.sources=sources();self.evidence={'formal':fp(m.PLAN)}
        self.snapshot=dict(old210={'all':'retained'},formal_roles=dict(control=dict(files={}),backup=dict(files={})),
                           immutable_root_count=212,mutable_reserved_output=str(m.OUT))
        self.report=dict(retained_resources=dict(root_snapshot={'all':'retained'}),control_inventory={},backup_inventory={})
        self.rp,self.tp=fp(m.CLEAN_REPORT),fp(m.CLEAN_TOOL)
        self.value=dict(schema=m.BASELINE_SCHEMA,status=m.BASELINE_STATUS,transport_started=False,source_pins=self.old,
            root_paths=old_roots(),evidence_pins=self.evidence,clean_report=self.report,clean_report_sha256=m.digest(self.report),
            clean_report_pin=self.rp,clean_tool_pin=self.tp,snapshot=self.snapshot,
            capture_source_pins={n:p for n,p in self.sources.items() if n not in self.old},
            environment={'host':'fixed'},budget=budget(),owner_started=10)
        self.stack=ExitStack();self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.object(m,'frozen_basis',return_value=(dict(sources=self.old,root_paths=old_roots(),evidence_pins=self.evidence),self.evidence)))
        self.stack.enter_context(patch.object(m,'validate_clean_audit'))
        self.stack.enter_context(patch.object(m.build,'environment',return_value={'host':'fixed'}))
        self.stack.enter_context(patch.object(m,'read',side_effect=lambda p,c:(self.report,self.rp) if Path(p)==m.CLEAN_REPORT else ({},self.tp)))
        self.verify=self.stack.enter_context(patch.object(m,'verify'))

    def test_complete_captured_eight_sources_verified(self):
        m.validate_baseline(self.value);self.assertEqual(self.verify.call_count,8)

    def test_source_snapshot_or_capture_evidence_drift_refused(self):
        v=copy.deepcopy(self.value);v['capture_source_pins'].pop(next(iter(v['capture_source_pins'])))
        with self.assertRaises(Exception):m.validate_baseline(v)
        for key,value in (('immutable_root_count',213),('mutable_reserved_output','/outside'),('old210',{'changed':True})):
            v=copy.deepcopy(self.value);v['snapshot'][key]=value
            with self.subTest(key=key),self.assertRaises(Exception):m.validate_baseline(v)
        v=copy.deepcopy(self.value);v['clean_report_pin']['sha256']='b'*64
        with self.assertRaises(Exception):m.validate_baseline(v)
        self.verify.side_effect=ValueError('captured bytes changed')
        with self.assertRaises(Exception):m.validate_baseline(self.value)

    def terminal(self,*,code=0,session=False,owner=10,elapsed=2,extra=False):
        bp=fp(m.BASELINE);end=dict(status=m.BASELINE_STATUS,report_pin=bp,owner_started=owner,budget=budget(elapsed))
        row=dict(exit_code=code,output=('{}\n' if extra else '')+json.dumps(end))
        if session:row['session_id']=1
        def read(path,check):
            return {m.BASELINE:(self.value,bp),m.BASELINE_TOOL:(dict(calls=[row]),fp(m.BASELINE_TOOL)),
                    m.CLEAN_REPORT:(self.report,self.rp),m.CLEAN_TOOL:({},self.tp)}[Path(path)]
        with patch.object(m,'read',side_effect=read):return m.load_baseline()

    def test_actual_terminal_owner_exit_and_publication_budget(self):
        self.assertEqual(self.terminal()[0],self.value)
        for kw in (dict(code=False),dict(code=1),dict(session=True),dict(owner=11),dict(elapsed=.5),dict(extra=True)):
            with self.subTest(kw=kw),self.assertRaises(Exception):self.terminal(**kw)


if __name__=='__main__':unittest.main()
